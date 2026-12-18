"""Offline unit tests for the isolated ``--render-local`` CLI and batch runner (BOT-028).

All tests run under the autouse ``no_real_network`` fixture with ``FakeAssetProvider``
and fake renderers — zero real FFmpeg, Node.js, Remotion, SQLite, Telegram, S3,
Instagram, or APScheduler calls.
"""

from __future__ import annotations

import ast
import json
import logging
import os
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any

import pytest

import main
from src.content_plan.models import ContentPlan
from src.rendering.local_runner import run_render_local
from src.rendering.quality_gate import QualityGateResult
from src.rendering.renderer import QualityGateError, RenderError, RenderResult
from src.services.gemini_content_generator import ContentPlanGenerationError
from src.utils.config_loader import Config


FIXED_PASSING_METRICS: dict[str, Any] = {
    "width": 1080,
    "height": 1920,
    "fps": "30/1",
    "video_codec": "h264",
    "audio_codec": "aac",
    "duration_s": 12.0,
    "integrated_lufs": -14.0,
    "true_peak_dbtp": -1.2,
    "file_size": 2048,
}


def _make_plan_dict(
    *,
    plan_id: str = "plan-001",
    seed: int = 42,
    music_path: str | None = None,
    asset_source: str = "mflux",
    asset_path_a: str | None = None,
    asset_path_b: str | None = None,
    hook: str = "Watch until the drop",
    language: str = "en",
) -> dict[str, Any]:
    """Build a valid 2-scene, 12 s contiguous ContentPlan dict."""
    return {
        "plan_id": plan_id,
        "language": language,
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
                "visual_prompt": "neon alley at midnight, vertical 9:16",
                "negative_prompt": "blurry, watermark",
                "asset_source": asset_source,
                "asset_path": asset_path_a,
                "motion_preset": "push_in",
                "transition": "cut",
                "color_grade": "cinematic_dark",
                "on_screen_text": "First beat",
            },
            {
                "scene_id": "scene-2",
                "start_sec": 6.0,
                "end_sec": 12.0,
                "duration_sec": 6.0,
                "visual_prompt": "rainy rooftop overlooking skyline, vertical 9:16",
                "negative_prompt": "text, logo",
                "asset_source": asset_source,
                "asset_path": asset_path_b,
                "motion_preset": "pan_left",
                "transition": "fade",
                "color_grade": "warm_film",
                "on_screen_text": "Second beat",
            },
        ],
        "hook": hook,
        "caption": "Late night motion test #reels",
        "music_path": music_path,
        "voiceover_text": None,
        "voiceover_audio_path": None,
        "accessibility_description": "Two dark urban scenes with text overlays",
    }


def _write_plan_file(path: Path, plan_dict: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(plan_dict, indent=2) + "\n", encoding="utf-8")
    return path


def _make_fake_renderer(
    *,
    fail_map: dict[str, Exception] | None = None,
    recorded_plans: list[ContentPlan] | None = None,
):
    """Build a fake ``render_plan`` callable that writes MP4 + sidecar only on success."""
    failures = fail_map or {}
    calls = recorded_plans if recorded_plans is not None else []

    def _fake_render_plan(
        plan: ContentPlan | dict[str, Any],
        *,
        config: Config | None = None,
        asset_root: Path | None = None,
        output_root: Path | None = None,
        **kwargs: Any,
    ) -> RenderResult:
        del config, kwargs
        assert asset_root is not None
        assert output_root is not None
        validated = (
            plan
            if isinstance(plan, ContentPlan)
            else ContentPlan.validate_with_asset_root(plan, asset_root)
        )
        calls.append(validated)

        if validated.plan_id in failures:
            raise failures[validated.plan_id]

        resolved_out = Path(output_root).resolve()
        resolved_out.mkdir(parents=True, exist_ok=True)
        video_path = resolved_out / f"{validated.plan_id}.mp4"
        metadata_path = resolved_out / f"{validated.plan_id}.render.json"
        metadata = {"schema_version": 1, "plan_id": validated.plan_id, "seed": validated.seed}
        video_path.write_bytes(b"fake-mp4-bytes")
        metadata_path.write_text(json.dumps(metadata) + "\n", encoding="utf-8")
        gate = QualityGateResult(
            passed=True,
            violations=[],
            metrics=dict(FIXED_PASSING_METRICS),
        )
        return RenderResult(
            video_path=video_path,
            metadata_path=metadata_path,
            metadata=metadata,
            gate=gate,
        )

    return _fake_render_plan


@pytest.fixture()
def local_env(tmp_path: Path) -> dict[str, Any]:
    assets_dir = tmp_path / "assets"
    music_dir = assets_dir / "music"
    music_dir.mkdir(parents=True)
    (music_dir / "01_dark_phonk.m4a").write_bytes(b"fake-music-track-bytes")

    out_dir = tmp_path / "out"
    plans_dir = tmp_path / "plans"
    plans_dir.mkdir()
    manifest_path = out_dir / "render-local-manifest.json"

    config = Config(
        {
            "paths": {
                "asset_root": str(assets_dir),
                "output_root": str(out_dir),
            }
        }
    )
    return {
        "assets_dir": assets_dir,
        "music_dir": music_dir,
        "out_dir": out_dir,
        "plans_dir": plans_dir,
        "manifest_path": manifest_path,
        "config": config,
    }


def test_end_to_end_cli_isolation_and_no_db(
    local_env: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """AC2 & AC6: --render-local runs end-to-end via main.main without touching DB/Telegram/S3/IG/APScheduler."""
    plan_file = _write_plan_file(
        local_env["plans_dir"] / "p1.json",
        _make_plan_dict(plan_id="plan-e2e-001", seed=101),
    )

    rendered: list[ContentPlan] = []
    monkeypatch.setattr(
        "src.rendering.local_runner.render_plan",
        _make_fake_renderer(recorded_plans=rendered),
    )
    monkeypatch.setattr(main, "get_config_instance", lambda: local_env["config"])

    def _forbid(label: str):
        def _boom(*args: Any, **kwargs: Any) -> Any:
            raise AssertionError(f"Forbidden component initialized/called in --render-local: {label}")

        return _boom

    monkeypatch.setattr(main, "setup_database", _forbid("main.setup_database"))
    monkeypatch.setattr("src.database.get_engine", _forbid("src.database.get_engine"))
    monkeypatch.setattr("src.controllers.TelegramBot", _forbid("TelegramBot"))
    monkeypatch.setattr("src.controllers.telegram_bot.TelegramBot", _forbid("TelegramBot"))
    monkeypatch.setattr("src.controllers.BotOrchestrator", _forbid("BotOrchestrator"))
    monkeypatch.setattr("src.controllers.orchestrator.BotOrchestrator", _forbid("BotOrchestrator"))
    monkeypatch.setattr("src.services.instagram.InstagramService", _forbid("InstagramService"))
    monkeypatch.setattr(
        "apscheduler.schedulers.asyncio.AsyncIOScheduler",
        _forbid("AsyncIOScheduler"),
    )
    monkeypatch.setattr("boto3.client", _forbid("boto3.client"))
    monkeypatch.setattr("boto3.resource", _forbid("boto3.resource"))

    with pytest.raises(SystemExit) as exc_info:
        main.main(
            [
                "--render-local",
                "--plans",
                str(plan_file),
                "--manifest",
                str(local_env["manifest_path"]),
                "--asset-provider",
                "fake",
            ]
        )

    assert exc_info.value.code == 0
    assert len(rendered) == 1
    assert rendered[0].plan_id == "plan-e2e-001"
    assert rendered[0].music_path == "music/01_dark_phonk.m4a"
    for scene in rendered[0].scenes:
        assert scene.asset_path is not None
        assert scene.asset_path.startswith("fake/")
        assert (local_env["assets_dir"] / scene.asset_path).is_file()

    expected_mp4 = local_env["out_dir"].resolve() / "plan-e2e-001.mp4"
    expected_meta = local_env["out_dir"].resolve() / "plan-e2e-001.render.json"
    assert expected_mp4.is_file()
    assert expected_meta.is_file()

    manifest = json.loads(local_env["manifest_path"].read_text(encoding="utf-8"))
    assert manifest["schema_version"] == 1
    entry = manifest["plans"]["plan-e2e-001"]
    assert entry["status"] == "succeeded"
    assert entry["output_path"] == str(expected_mp4)
    assert entry["metadata_path"] == str(expected_meta)
    assert entry["error"] is None
    assert entry["attempts"] == 1

    stdout = capsys.readouterr().out
    assert "succeeded=1" in stdout
    assert str(expected_mp4) in stdout


def test_resumable_batch_manifest_skips_succeeded_and_retries_failed(
    local_env: dict[str, Any],
) -> None:
    """AC3: 1 of 3 plans fails; re-running renders only the previously failed plan."""
    p1 = _write_plan_file(
        local_env["plans_dir"] / "01.json", _make_plan_dict(plan_id="batch-1", seed=1)
    )
    p2 = _write_plan_file(
        local_env["plans_dir"] / "02.json", _make_plan_dict(plan_id="batch-2", seed=2)
    )
    p3 = _write_plan_file(
        local_env["plans_dir"] / "03.json", _make_plan_dict(plan_id="batch-3", seed=3)
    )

    first_calls: list[ContentPlan] = []
    first_exit = run_render_local(
        plan_paths=[p1, p2, p3],
        manifest_path=local_env["manifest_path"],
        asset_provider="fake",
        config=local_env["config"],
        asset_root=local_env["assets_dir"],
        output_root=local_env["out_dir"],
        render_fn=_make_fake_renderer(
            fail_map={"batch-2": RenderError("simulated Remotion crash")},
            recorded_plans=first_calls,
        ),
    )

    assert first_exit == 1
    assert [p.plan_id for p in first_calls] == ["batch-1", "batch-2", "batch-3"]

    manifest_after_first = json.loads(local_env["manifest_path"].read_text(encoding="utf-8"))
    assert manifest_after_first["plans"]["batch-1"]["status"] == "succeeded"
    assert manifest_after_first["plans"]["batch-1"]["attempts"] == 1
    assert manifest_after_first["plans"]["batch-2"]["status"] == "failed"
    assert manifest_after_first["plans"]["batch-2"]["output_path"] is None
    assert manifest_after_first["plans"]["batch-2"]["metadata_path"] is None
    assert "simulated Remotion crash" in manifest_after_first["plans"]["batch-2"]["error"]
    assert manifest_after_first["plans"]["batch-2"]["attempts"] == 1
    assert manifest_after_first["plans"]["batch-3"]["status"] == "succeeded"
    assert manifest_after_first["plans"]["batch-3"]["attempts"] == 1
    assert not (local_env["out_dir"] / "batch-2.mp4").exists()

    second_calls: list[ContentPlan] = []
    second_exit = run_render_local(
        plan_paths=[p1, p2, p3],
        manifest_path=local_env["manifest_path"],
        asset_provider="fake",
        config=local_env["config"],
        asset_root=local_env["assets_dir"],
        output_root=local_env["out_dir"],
        render_fn=_make_fake_renderer(recorded_plans=second_calls),
    )

    assert second_exit == 0
    assert [p.plan_id for p in second_calls] == ["batch-2"]

    manifest_after_second = json.loads(local_env["manifest_path"].read_text(encoding="utf-8"))
    assert manifest_after_second["plans"]["batch-1"]["status"] == "succeeded"
    assert manifest_after_second["plans"]["batch-1"]["attempts"] == 1
    assert manifest_after_second["plans"]["batch-2"]["status"] == "succeeded"
    assert manifest_after_second["plans"]["batch-2"]["attempts"] == 2
    assert manifest_after_second["plans"]["batch-2"]["error"] is None
    assert manifest_after_second["plans"]["batch-2"]["output_path"] == str(
        local_env["out_dir"].resolve() / "batch-2.mp4"
    )
    assert manifest_after_second["plans"]["batch-3"]["status"] == "succeeded"
    assert manifest_after_second["plans"]["batch-3"]["attempts"] == 1


def test_rerenders_when_output_deleted_or_plan_changed(
    local_env: dict[str, Any],
) -> None:
    """Succeeded plans are re-rendered if their MP4 is deleted or plan JSON changes."""
    p_deleted = _write_plan_file(
        local_env["plans_dir"] / "a.json",
        _make_plan_dict(plan_id="plan-deleted", seed=10),
    )
    p_changed = _write_plan_file(
        local_env["plans_dir"] / "b.json",
        _make_plan_dict(plan_id="plan-changed", seed=20, hook="Original hook"),
    )

    run1_calls: list[ContentPlan] = []
    assert (
        run_render_local(
            plan_paths=[p_deleted, p_changed],
            manifest_path=local_env["manifest_path"],
            asset_provider="fake",
            config=local_env["config"],
            asset_root=local_env["assets_dir"],
            output_root=local_env["out_dir"],
            render_fn=_make_fake_renderer(recorded_plans=run1_calls),
        )
        == 0
    )
    assert [p.plan_id for p in run1_calls] == ["plan-deleted", "plan-changed"]

    # Delete output for plan-deleted and mutate JSON for plan-changed
    (local_env["out_dir"] / "plan-deleted.mp4").unlink()
    _write_plan_file(
        p_changed,
        _make_plan_dict(plan_id="plan-changed", seed=20, hook="Updated hook"),
    )

    run2_calls: list[ContentPlan] = []
    assert (
        run_render_local(
            plan_paths=[p_deleted, p_changed],
            manifest_path=local_env["manifest_path"],
            asset_provider="fake",
            config=local_env["config"],
            asset_root=local_env["assets_dir"],
            output_root=local_env["out_dir"],
            render_fn=_make_fake_renderer(recorded_plans=run2_calls),
        )
        == 0
    )
    assert [p.plan_id for p in run2_calls] == ["plan-deleted", "plan-changed"]

    manifest = json.loads(local_env["manifest_path"].read_text(encoding="utf-8"))
    assert manifest["plans"]["plan-deleted"]["attempts"] == 2
    assert manifest["plans"]["plan-changed"]["attempts"] == 2

    # Unchanged third run should skip both
    run3_calls: list[ContentPlan] = []
    assert (
        run_render_local(
            plan_paths=[p_deleted, p_changed],
            manifest_path=local_env["manifest_path"],
            asset_provider="fake",
            config=local_env["config"],
            asset_root=local_env["assets_dir"],
            output_root=local_env["out_dir"],
            render_fn=_make_fake_renderer(recorded_plans=run3_calls),
        )
        == 0
    )
    assert run3_calls == []


def test_structured_log_fields_for_scenes_and_plan(
    local_env: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """AC4: Per-scene and per-plan log records carry all six structured fields."""
    plan_file = _write_plan_file(
        local_env["plans_dir"] / "structured.json",
        _make_plan_dict(plan_id="plan-log-001", seed=777),
    )

    with caplog.at_level(logging.INFO, logger="src.rendering.local_runner"):
        exit_code = run_render_local(
            plan_paths=[plan_file],
            manifest_path=local_env["manifest_path"],
            asset_provider="fake",
            config=local_env["config"],
            asset_root=local_env["assets_dir"],
            output_root=local_env["out_dir"],
            render_fn=_make_fake_renderer(),
        )

    assert exit_code == 0

    runner_records = [
        rec for rec in caplog.records if rec.name == "src.rendering.local_runner"
    ]
    assert len(runner_records) == 3

    required_fields = ("plan_id", "scene_id", "provider", "seed", "status", "output_path")
    for rec in runner_records:
        for attr in required_fields:
            assert hasattr(rec, attr), f"Missing structured attribute {attr!r}"
        parsed = json.loads(rec.getMessage())
        for attr in required_fields:
            assert attr in parsed
            assert parsed[attr] == getattr(rec, attr)

    scene_records = [rec for rec in runner_records if rec.scene_id is not None]
    plan_records = [rec for rec in runner_records if rec.scene_id is None]

    assert [rec.scene_id for rec in scene_records] == ["scene-1", "scene-2"]
    for rec in scene_records:
        assert rec.plan_id == "plan-log-001"
        assert rec.provider == "fake"
        assert rec.seed == 777
        assert rec.status == "asset_ready"
        assert isinstance(rec.output_path, str)
        assert Path(rec.output_path).is_file()

    assert len(plan_records) == 1
    plan_rec = plan_records[0]
    assert plan_rec.plan_id == "plan-log-001"
    assert plan_rec.scene_id is None
    assert plan_rec.provider == "remotion"
    assert plan_rec.seed == 777
    assert plan_rec.status == "succeeded"
    assert plan_rec.output_path == str(local_env["out_dir"].resolve() / "plan-log-001.mp4")


@pytest.mark.parametrize(
    ("failure_exc", "expected_log_status", "expected_error_substring"),
    [
        (
            RenderError("Remotion render exited with code 1"),
            "failed",
            "Remotion render exited with code 1",
        ),
        (
            QualityGateError(
                "quality gate failed: integrated loudness -22.0 LUFS outside [-15.5, -12.5]",
                result=QualityGateResult(
                    passed=False,
                    violations=["integrated loudness -22.0 LUFS outside [-15.5, -12.5]"],
                    metrics={**FIXED_PASSING_METRICS, "integrated_lufs": -22.0},
                ),
            ),
            "qc_failed",
            "-22.0 LUFS",
        ),
    ],
    ids=["render-error", "quality-gate-error"],
)
def test_render_and_quality_gate_failures_exit_nonzero_and_hide_broken_mp4(
    local_env: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
    failure_exc: Exception,
    expected_log_status: str,
    expected_error_substring: str,
) -> None:
    """AC5: RenderError and QualityGateError exit non-zero without reporting a broken MP4."""
    plan_id = "plan-fail-001"
    plan_file = _write_plan_file(
        local_env["plans_dir"] / "fail.json",
        _make_plan_dict(plan_id=plan_id, seed=55),
    )

    with caplog.at_level(logging.INFO, logger="src.rendering.local_runner"):
        exit_code = run_render_local(
            plan_paths=[plan_file],
            manifest_path=local_env["manifest_path"],
            asset_provider="fake",
            config=local_env["config"],
            asset_root=local_env["assets_dir"],
            output_root=local_env["out_dir"],
            render_fn=_make_fake_renderer(fail_map={plan_id: failure_exc}),
        )

    assert exit_code == 1
    assert not (local_env["out_dir"] / f"{plan_id}.mp4").exists()

    manifest = json.loads(local_env["manifest_path"].read_text(encoding="utf-8"))
    entry = manifest["plans"][plan_id]
    assert entry["status"] == "failed"
    assert entry["output_path"] is None
    assert entry["metadata_path"] is None
    assert isinstance(entry["error"], str)
    assert expected_error_substring in entry["error"]
    assert entry["attempts"] == 1

    plan_log_records = [
        rec
        for rec in caplog.records
        if rec.name == "src.rendering.local_runner" and rec.scene_id is None
    ]
    assert len(plan_log_records) == 1
    assert plan_log_records[0].levelno == logging.ERROR
    assert plan_log_records[0].plan_id == plan_id
    assert plan_log_records[0].status == expected_log_status
    assert plan_log_records[0].output_path is None

    for rec in caplog.records:
        if rec.name == "src.rendering.local_runner" and rec.output_path is not None:
            assert not str(rec.output_path).endswith(".mp4")

    stdout = capsys.readouterr().out
    assert "failed=1" in stdout
    assert f"{plan_id}.mp4" not in stdout
    assert ".mp4" not in stdout


def test_missing_music_fails_without_calling_renderer(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """DEC-042: Missing tracks under <asset_root>/music fails without calling renderer."""
    assets_dir = tmp_path / "assets_no_music"
    assets_dir.mkdir()
    out_dir = tmp_path / "out"
    manifest_path = out_dir / "render-local-manifest.json"
    plan_file = _write_plan_file(
        tmp_path / "plan.json",
        _make_plan_dict(plan_id="plan-nomusic", seed=7, music_path=None),
    )

    def _never_called(*args: Any, **kwargs: Any) -> RenderResult:
        raise AssertionError("Renderer must not be called when no music track is available")

    exit_code = run_render_local(
        plan_paths=[plan_file],
        manifest_path=manifest_path,
        asset_provider="fake",
        asset_root=assets_dir,
        output_root=out_dir,
        render_fn=_never_called,
    )

    assert exit_code == 1
    assert not (out_dir / "plan-nomusic.mp4").exists()

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entry = manifest["plans"]["plan-nomusic"]
    assert entry["status"] == "failed"
    assert entry["output_path"] is None
    assert "DEC-042" in entry["error"]
    assert "music_path is required" in entry["error"]

    stdout = capsys.readouterr().out
    assert ".mp4" not in stdout


def test_deterministic_music_selection_by_seed(local_env: dict[str, Any]) -> None:
    """When plan.music_path is None, tracks in <asset_root>/music/ are picked by seed % N."""
    (local_env["music_dir"] / "02_ambient.mp3").write_bytes(b"track-2")
    (local_env["music_dir"] / "03_synth.wav").write_bytes(b"track-3")
    (local_env["music_dir"] / "ignore.txt").write_text("not audio", encoding="utf-8")

    # Sorted audio tracks: [01_dark_phonk.m4a, 02_ambient.mp3, 03_synth.wav]
    p_seed_4 = _write_plan_file(
        local_env["plans_dir"] / "s4.json",
        _make_plan_dict(plan_id="plan-seed-4", seed=4, music_path=None),
    )
    rendered: list[ContentPlan] = []
    exit_code = run_render_local(
        plan_paths=[p_seed_4],
        manifest_path=local_env["manifest_path"],
        asset_provider="fake",
        config=local_env["config"],
        asset_root=local_env["assets_dir"],
        output_root=local_env["out_dir"],
        render_fn=_make_fake_renderer(recorded_plans=rendered),
    )

    assert exit_code == 0
    assert rendered[0].music_path == "music/02_ambient.mp3"  # 4 % 3 == 1


def test_count_mode_persists_plans_and_handles_generator_errors(
    local_env: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Count mode persists generated plans under <output_root>/plans/ and reports generator failures."""
    class _FakeGenerator:
        def __init__(self, plans: list[ContentPlan | Exception]) -> None:
            self._items = list(plans)
            self.calls: list[dict[str, Any]] = []

        def generate_content_plan(
            self,
            *,
            theme: str | None = None,
            language: str = "en",
            asset_root: Path | None = None,
        ) -> ContentPlan:
            self.calls.append({"theme": theme, "language": language, "asset_root": asset_root})
            item = self._items.pop(0)
            if isinstance(item, Exception):
                raise item
            return item

    plan_a = ContentPlan.validate_with_asset_root(
        _make_plan_dict(plan_id="gen-001", seed=11), local_env["assets_dir"]
    )
    plan_b = ContentPlan.validate_with_asset_root(
        _make_plan_dict(plan_id="gen-002", seed=22), local_env["assets_dir"]
    )

    # Happy path: 2 generated plans
    gen_ok = _FakeGenerator([plan_a, plan_b])
    exit_ok = run_render_local(
        count=2,
        theme="sigma_mindset",
        language="en",
        manifest_path=local_env["manifest_path"],
        asset_provider="fake",
        config=local_env["config"],
        asset_root=local_env["assets_dir"],
        output_root=local_env["out_dir"],
        render_fn=_make_fake_renderer(),
        plan_generator=gen_ok,
    )

    assert exit_ok == 0
    assert len(gen_ok.calls) == 2
    assert all(c["theme"] == "sigma_mindset" and c["language"] == "en" for c in gen_ok.calls)

    persisted_a = local_env["out_dir"] / "plans" / "gen-001.json"
    persisted_b = local_env["out_dir"] / "plans" / "gen-002.json"
    assert persisted_a.is_file()
    assert persisted_b.is_file()
    assert json.loads(persisted_a.read_text(encoding="utf-8"))["plan_id"] == "gen-001"
    assert (local_env["out_dir"] / "gen-001.mp4").is_file()
    assert (local_env["out_dir"] / "gen-002.mp4").is_file()

    # Partial generator failure: 1 failure + 1 success -> exit 1
    plan_c = ContentPlan.validate_with_asset_root(
        _make_plan_dict(plan_id="gen-003", seed=33), local_env["assets_dir"]
    )
    gen_partial = _FakeGenerator(
        [
            ContentPlanGenerationError("Gemini quota exhausted", attempts=3),
            plan_c,
        ]
    )
    with caplog.at_level(logging.INFO, logger="src.rendering.local_runner"):
        exit_partial = run_render_local(
            count=2,
            manifest_path=local_env["manifest_path"],
            asset_provider="fake",
            config=local_env["config"],
            asset_root=local_env["assets_dir"],
            output_root=local_env["out_dir"],
            render_fn=_make_fake_renderer(),
            plan_generator=gen_partial,
        )

    assert exit_partial == 1
    assert (local_env["out_dir"] / "gen-003.mp4").is_file()
    assert any(
        rec.name == "src.rendering.local_runner"
        and rec.levelno == logging.ERROR
        and rec.plan_id is None
        and rec.status == "failed"
        and rec.output_path is None
        for rec in caplog.records
    )


@pytest.mark.parametrize(
    "bad_argv",
    [
        ["--render-local"],
        ["--render-local", "--count", "2", "--plans", "a.json"],
        ["--render-local", "--plans", "a.json", "--theme", "sigma_mindset"],
        ["--render-local", "--plans", "a.json", "--language", "tr"],
        ["--render-local", "--count", "0"],
        ["--count", "2"],
        ["--plans", "a.json"],
        ["--manifest", "manifest.json"],
        ["--asset-provider", "fake"],
        ["--regenerate-assets"],
        ["--render-local", "--plans", "a.json", "--generate", "1"],
    ],
    ids=[
        "render-local-alone",
        "both-count-and-plans",
        "theme-with-plans",
        "language-with-plans",
        "count-zero",
        "count-without-render-local",
        "plans-without-render-local",
        "manifest-without-render-local",
        "provider-without-render-local",
        "regenerate-assets-without-render-local",
        "render-local-with-generate",
    ],
)
def test_cli_argument_validation_errors_exit_2(bad_argv: list[str]) -> None:
    """Invalid --render-local flag combinations exit with code 2 via parser.error."""
    with pytest.raises(SystemExit) as exc_info:
        main.main(bad_argv)
    assert exc_info.value.code == 2


def test_duplicate_plan_id_exits_2_without_rendering(local_env: dict[str, Any]) -> None:
    """Duplicate plan_id across input plan files returns exit 2 before any rendering."""
    p1 = _write_plan_file(
        local_env["plans_dir"] / "dup1.json",
        _make_plan_dict(plan_id="dup-plan", seed=1),
    )
    p2 = _write_plan_file(
        local_env["plans_dir"] / "dup2.json",
        _make_plan_dict(plan_id="dup-plan", seed=2),
    )

    def _never_called(*args: Any, **kwargs: Any) -> RenderResult:
        raise AssertionError("Renderer must not be called when duplicate plan_id exists")

    exit_code = run_render_local(
        plan_paths=[p1, p2],
        manifest_path=local_env["manifest_path"],
        asset_provider="fake",
        config=local_env["config"],
        asset_root=local_env["assets_dir"],
        output_root=local_env["out_dir"],
        render_fn=_never_called,
    )

    assert exit_code == 2
    assert not local_env["manifest_path"].exists()


def test_corrupt_manifest_exits_2_without_overwriting(local_env: dict[str, Any]) -> None:
    """A corrupt manifest exits 2 and is preserved untouched on disk."""
    local_env["manifest_path"].parent.mkdir(parents=True, exist_ok=True)
    corrupt_content = "{not valid json"
    local_env["manifest_path"].write_text(corrupt_content, encoding="utf-8")

    p1 = _write_plan_file(
        local_env["plans_dir"] / "p1.json",
        _make_plan_dict(plan_id="plan-corrupt-manifest", seed=1),
    )

    def _never_called(*args: Any, **kwargs: Any) -> RenderResult:
        raise AssertionError("Renderer must not be called with a corrupt manifest")

    exit_code = run_render_local(
        plan_paths=[p1],
        manifest_path=local_env["manifest_path"],
        asset_provider="fake",
        config=local_env["config"],
        asset_root=local_env["assets_dir"],
        output_root=local_env["out_dir"],
        render_fn=_never_called,
    )

    assert exit_code == 2
    assert local_env["manifest_path"].read_text(encoding="utf-8") == corrupt_content


def test_unknown_provider_exits_2_without_rendering(local_env: dict[str, Any]) -> None:
    """An unknown --asset-provider exits 2 before rendering anything."""
    p1 = _write_plan_file(
        local_env["plans_dir"] / "p1.json",
        _make_plan_dict(plan_id="plan-bad-provider", seed=1),
    )

    def _never_called(*args: Any, **kwargs: Any) -> RenderResult:
        raise AssertionError("Renderer must not be called for unknown asset provider")

    exit_code = run_render_local(
        plan_paths=[p1],
        manifest_path=local_env["manifest_path"],
        asset_provider="nonexistent_provider",
        config=local_env["config"],
        asset_root=local_env["assets_dir"],
        output_root=local_env["out_dir"],
        render_fn=_never_called,
    )

    assert exit_code == 2


def test_plans_glob_expansion_sorted(local_env: dict[str, Any]) -> None:
    """Glob patterns passed to --plans are expanded in sorted order."""
    _write_plan_file(
        local_env["plans_dir"] / "b_second.json",
        _make_plan_dict(plan_id="plan-b", seed=2),
    )
    _write_plan_file(
        local_env["plans_dir"] / "a_first.json",
        _make_plan_dict(plan_id="plan-a", seed=1),
    )

    rendered: list[ContentPlan] = []
    exit_code = run_render_local(
        plan_paths=[str(local_env["plans_dir"] / "*.json")],
        manifest_path=local_env["manifest_path"],
        asset_provider="fake",
        config=local_env["config"],
        asset_root=local_env["assets_dir"],
        output_root=local_env["out_dir"],
        render_fn=_make_fake_renderer(recorded_plans=rendered),
    )

    assert exit_code == 0
    assert [p.plan_id for p in rendered] == ["plan-a", "plan-b"]


def test_local_runner_and_main_have_no_forbidden_top_level_imports() -> None:
    """Static check ensuring local_runner.py and main.py top-level never import forbidden modules."""
    forbidden_prefixes = (
        "src.controllers",
        "src.database",
        "src.services.instagram",
        "telegram",
        "boto3",
        "apscheduler",
    )
    repo_root = Path(__file__).resolve().parents[2]

    for rel_path, top_level_only in (
        ("src/rendering/local_runner.py", False),
        ("main.py", True),
    ):
        tree = ast.parse((repo_root / rel_path).read_text(encoding="utf-8"))
        nodes = tree.body if top_level_only else list(ast.walk(tree))
        imported_modules: list[str] = []
        for node in nodes:
            if isinstance(node, ast.Import):
                imported_modules.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_modules.append(node.module)

        for mod in imported_modules:
            for prefix in forbidden_prefixes:
                assert not (mod == prefix or mod.startswith(f"{prefix}.")), (
                    f"{rel_path} must not import {mod!r}"
                )


def _run_fresh_isolated_subprocess(
    *,
    script: str,
    repo_root: Path,
    assets_dir: Path,
    out_dir: Path,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = {
        key: value
        for key, value in os.environ.items()
        if key in {"PATH", "HOME", "TMPDIR", "TEMP", "TMP", "LANG", "LC_ALL"}
    }
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["ASSET_ROOT"] = str(assets_dir)
    env["OUTPUT_ROOT"] = str(out_dir)
    if extra_env:
        env.update(extra_env)

    return subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def test_fresh_process_count_mode_blocks_forbidden_imports(
    local_env: dict[str, Any],
) -> None:
    """Count mode in a fresh process succeeds even when publishing/DB/scheduler imports are blocked."""
    repo_root = Path(__file__).resolve().parents[2]
    plan_payload = _make_plan_dict(plan_id="plan-fresh-count-001", seed=88)
    # Gemini multi-scene responses use the BOT-036 line-derived image prompt format.
    plan_payload["visual_anchor"] = {
        "subject": "a lean man in a black overcoat",
        "palette": "deep teal and sodium orange",
        "lighting": "low-key night light",
        "style": "photorealistic 35mm film photograph",
    }
    for scene, line, keywords, prompt in (
        (
            plan_payload["scenes"][0],
            "First step alone.",
            ["step", "alone"],
            "The man takes his first step alone into an empty alley at midnight",
        ),
        (
            plan_payload["scenes"][1],
            "Second chance earned.",
            ["chance", "earned"],
            "The man catches his breath after a hard climb, a second chance finally earned",
        ),
    ):
        scene.update(on_screen_text=line, line_keywords=keywords, visual_prompt=prompt)

    script = textwrap.dedent(
        f"""
        import importlib.abc
        import json
        import socket
        import sys
        import types
        from pathlib import Path

        # Block any real outbound network connections
        def _block_connect(self, *args, **kwargs):
            raise RuntimeError("Real network disabled in fresh-process isolation test")
        socket.socket.connect = _block_connect

        FORBIDDEN = (
            "boto3",
            "botocore",
            "telegram",
            "apscheduler",
            "sqlalchemy",
            "src.controllers",
            "src.database",
            "src.services.instagram",
        )

        class _ForbiddenImportBlocker(importlib.abc.MetaPathFinder):
            def find_spec(self, fullname, path, target=None):
                for prefix in FORBIDDEN:
                    if fullname == prefix or fullname.startswith(prefix + "."):
                        raise ModuleNotFoundError(f"Blocked forbidden import: {{fullname}}")
                return None

        sys.meta_path.insert(0, _ForbiddenImportBlocker())
        for mod_name in FORBIDDEN:
            sys.modules[mod_name] = None

        # Inject a fake google.genai client so GeminiContentGenerator runs offline
        # without pre-importing src.services
        plan_json = {json.dumps(json.dumps(plan_payload))}
        fake_google = types.ModuleType("google")
        fake_genai = types.ModuleType("google.genai")

        class _FakeResponse:
            def __init__(self, text):
                self.text = text

        class _FakeModels:
            def generate_content(self, *, model, contents, config=None):
                return _FakeResponse(plan_json)

        class _FakeClient:
            def __init__(self, *, api_key):
                self.api_key = api_key
                self.models = _FakeModels()

        fake_genai.Client = _FakeClient
        fake_google.genai = fake_genai
        sys.modules["google"] = fake_google
        sys.modules["google.genai"] = fake_genai

        import main
        import src.rendering.renderer as renderer_mod
        from src.rendering.quality_gate import QualityGateResult
        from src.rendering.renderer import RenderResult

        def _fake_render_plan(plan, *, config=None, asset_root=None, output_root=None, **kwargs):
            resolved_out = Path(output_root).resolve()
            resolved_out.mkdir(parents=True, exist_ok=True)
            video_path = resolved_out / f"{{plan.plan_id}}.mp4"
            metadata_path = resolved_out / f"{{plan.plan_id}}.render.json"
            metadata = {{"schema_version": 1, "plan_id": plan.plan_id, "seed": plan.seed}}
            video_path.write_bytes(b"fake-mp4-bytes")
            metadata_path.write_text(json.dumps(metadata) + "\\n", encoding="utf-8")
            return RenderResult(
                video_path=video_path,
                metadata_path=metadata_path,
                metadata=metadata,
                gate=QualityGateResult(passed=True, violations=[], metrics={{"duration_s": 12.0}}),
            )

        renderer_mod.render_plan = _fake_render_plan

        assert "src.services" not in sys.modules, "src.services must not be preloaded before count mode"

        exit_code = None
        try:
            main.main([
                "--render-local",
                "--count", "1",
                "--theme", "sigma_mindset",
                "--asset-provider", "fake",
                "--manifest", {json.dumps(str(local_env["manifest_path"]))},
            ])
        except SystemExit as exc:
            exit_code = exc.code

        assert exit_code == 0, f"Expected exit 0, got {{exit_code!r}}"
        assert "src.services.gemini_content_generator" in sys.modules, (
            "Count mode must have imported src.services.gemini_content_generator"
        )

        loaded_forbidden = [
            name
            for name, mod in sys.modules.items()
            if mod is not None
            and any(name == prefix or name.startswith(prefix + ".") for prefix in FORBIDDEN)
        ]
        assert loaded_forbidden == [], f"Forbidden modules were loaded: {{loaded_forbidden}}"
        """
    )

    proc = _run_fresh_isolated_subprocess(
        script=script,
        repo_root=repo_root,
        assets_dir=local_env["assets_dir"],
        out_dir=local_env["out_dir"],
        extra_env={"GEMINI_API_KEY": "fake-offline-key"},
    )

    assert proc.returncode == 0, (
        f"Fresh-process count-mode isolation failed (rc={proc.returncode}):\n"
        f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    assert (local_env["out_dir"] / "plans" / "plan-fresh-count-001.json").is_file()
    assert (local_env["out_dir"] / "plan-fresh-count-001.mp4").is_file()
    manifest = json.loads(local_env["manifest_path"].read_text(encoding="utf-8"))
    assert manifest["plans"]["plan-fresh-count-001"]["status"] == "succeeded"


def test_fresh_process_plans_mode_blocks_forbidden_imports(
    local_env: dict[str, Any],
) -> None:
    """Plans mode in a fresh process succeeds with forbidden imports blocked and never imports src.services."""
    repo_root = Path(__file__).resolve().parents[2]
    plan_file = _write_plan_file(
        local_env["plans_dir"] / "fresh_plan.json",
        _make_plan_dict(plan_id="plan-fresh-plans-001", seed=99),
    )

    script = textwrap.dedent(
        f"""
        import importlib.abc
        import json
        import socket
        import sys
        from pathlib import Path

        def _block_connect(self, *args, **kwargs):
            raise RuntimeError("Real network disabled in fresh-process isolation test")
        socket.socket.connect = _block_connect

        FORBIDDEN = (
            "boto3",
            "botocore",
            "telegram",
            "apscheduler",
            "sqlalchemy",
            "src.controllers",
            "src.database",
            "src.services",
        )

        class _ForbiddenImportBlocker(importlib.abc.MetaPathFinder):
            def find_spec(self, fullname, path, target=None):
                for prefix in FORBIDDEN:
                    if fullname == prefix or fullname.startswith(prefix + "."):
                        raise ModuleNotFoundError(f"Blocked forbidden import: {{fullname}}")
                return None

        sys.meta_path.insert(0, _ForbiddenImportBlocker())
        for mod_name in FORBIDDEN:
            sys.modules[mod_name] = None

        import main
        import src.rendering.renderer as renderer_mod
        from src.rendering.quality_gate import QualityGateResult
        from src.rendering.renderer import RenderResult

        def _fake_render_plan(plan, *, config=None, asset_root=None, output_root=None, **kwargs):
            resolved_out = Path(output_root).resolve()
            resolved_out.mkdir(parents=True, exist_ok=True)
            video_path = resolved_out / f"{{plan.plan_id}}.mp4"
            metadata_path = resolved_out / f"{{plan.plan_id}}.render.json"
            metadata = {{"schema_version": 1, "plan_id": plan.plan_id, "seed": plan.seed}}
            video_path.write_bytes(b"fake-mp4-bytes")
            metadata_path.write_text(json.dumps(metadata) + "\\n", encoding="utf-8")
            return RenderResult(
                video_path=video_path,
                metadata_path=metadata_path,
                metadata=metadata,
                gate=QualityGateResult(passed=True, violations=[], metrics={{"duration_s": 12.0}}),
            )

        renderer_mod.render_plan = _fake_render_plan

        exit_code = None
        try:
            main.main([
                "--render-local",
                "--plans", {json.dumps(str(plan_file))},
                "--asset-provider", "fake",
                "--manifest", {json.dumps(str(local_env["manifest_path"]))},
            ])
        except SystemExit as exc:
            exit_code = exc.code

        assert exit_code == 0, f"Expected exit 0, got {{exit_code!r}}"
        loaded_forbidden = [
            name
            for name, mod in sys.modules.items()
            if mod is not None
            and any(name == prefix or name.startswith(prefix + ".") for prefix in FORBIDDEN)
        ]
        assert loaded_forbidden == [], f"Forbidden modules were loaded: {{loaded_forbidden}}"
        """
    )

    proc = _run_fresh_isolated_subprocess(
        script=script,
        repo_root=repo_root,
        assets_dir=local_env["assets_dir"],
        out_dir=local_env["out_dir"],
    )

    assert proc.returncode == 0, (
        f"Fresh-process plans-mode isolation failed (rc={proc.returncode}):\n"
        f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    assert (local_env["out_dir"] / "plan-fresh-plans-001.mp4").is_file()
    manifest = json.loads(local_env["manifest_path"].read_text(encoding="utf-8"))
    assert manifest["plans"]["plan-fresh-plans-001"]["status"] == "succeeded"


def test_services_package_lazy_exports_preserve_backwards_compatibility() -> None:
    """Lazy exports in src.services still expose InstagramService, LLMProvider, and TemplateGenerator."""
    import src.services as services_pkg
    from src.services import InstagramService, LLMProvider, TemplateGenerator

    assert InstagramService is services_pkg.InstagramService
    assert LLMProvider is services_pkg.LLMProvider
    assert TemplateGenerator is services_pkg.TemplateGenerator
    for expected in ("InstagramService", "LLMProvider", "TemplateGenerator"):
        assert expected in dir(services_pkg)
    with pytest.raises(AttributeError):
        getattr(services_pkg, "NonExistentService")


def _make_fake_mflux_bin(tmp_path: Path) -> tuple[Path, Path]:
    """Create a stdlib-only fake mflux executable that counts calls and mimics *_1.png suffixing."""
    binary = tmp_path / "fake-mflux"
    calls_file = binary.with_suffix(".calls")
    binary.write_text(
        f"#!{sys.executable}\n"
        + """import os, struct, sys, zlib
from pathlib import Path

assert os.environ.get('HF_HUB_OFFLINE') == '1'
assert os.environ.get('TRANSFORMERS_OFFLINE') == '1'

args = sys.argv[1:]
def arg(name):
    return args[args.index(name) + 1]

calls_file = Path(__file__).with_suffix('.calls')
with calls_file.open('a', encoding='utf-8') as handle:
    handle.write(arg('--output') + '\\n')

out = Path(arg('--output'))
if out.exists():
    out = out.with_name(out.stem + '_1' + out.suffix)

w, h = int(arg('--width')), int(arg('--height'))
def chunk(kind, data):
    return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))

out.write_bytes(
    b'\\x89PNG\\r\\n\\x1a\\n'
    + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
    + chunk(b'IDAT', zlib.compress((b'\\x00' + b'\\x00\\x00\\x00' * w) * h, level=1))
    + chunk(b'IEND', b'')
)
""",
        encoding="utf-8",
    )
    binary.chmod(0o755)
    return binary, calls_file


def test_render_local_reuses_mflux_assets_and_regenerate_assets_forces_rerender(
    local_env: dict[str, Any],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Criterion 6: run_render_local reuses mflux assets across runs; regenerate_assets=True forces regeneration and re-render."""
    fake_mflux, calls_file = _make_fake_mflux_bin(tmp_path)
    config = Config(
        {
            "paths": {
                "asset_root": str(local_env["assets_dir"]),
                "output_root": str(local_env["out_dir"]),
            },
            "tools": {"mflux_bin": str(fake_mflux)},
        }
    )
    plan_file = _write_plan_file(
        local_env["plans_dir"] / "mflux_reuse.json",
        _make_plan_dict(plan_id="plan-mflux-reuse", seed=42, asset_source="mflux"),
    )

    # Run 1: renderer fails after assets are generated, so Run 2 reaches asset acquisition.
    run1_rendered: list[ContentPlan] = []
    exit_1 = run_render_local(
        plan_paths=[plan_file],
        manifest_path=local_env["manifest_path"],
        asset_provider="mflux",
        config=config,
        asset_root=local_env["assets_dir"],
        output_root=local_env["out_dir"],
        render_fn=_make_fake_renderer(
            fail_map={"plan-mflux-reuse": RenderError("first render fails")},
            recorded_plans=run1_rendered,
        ),
    )
    assert exit_1 == 1
    assert len(run1_rendered) == 1
    assert len(calls_file.read_text(encoding="utf-8").splitlines()) == 2

    # Run 2: same plan, renderer succeeds -> zero new mflux invocations (both scenes reused).
    run2_rendered: list[ContentPlan] = []
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="src.rendering.local_runner"):
        exit_2 = run_render_local(
            plan_paths=[plan_file],
            manifest_path=local_env["manifest_path"],
            asset_provider="mflux",
            config=config,
            asset_root=local_env["assets_dir"],
            output_root=local_env["out_dir"],
            render_fn=_make_fake_renderer(recorded_plans=run2_rendered),
        )
    assert exit_2 == 0
    assert len(run2_rendered) == 1
    assert len(calls_file.read_text(encoding="utf-8").splitlines()) == 2
    scene_logs_run2 = [
        rec
        for rec in caplog.records
        if rec.name == "src.rendering.local_runner" and rec.scene_id is not None
    ]
    assert [rec.status for rec in scene_logs_run2] == ["asset_reused", "asset_reused"]

    manifest_after_run2 = json.loads(local_env["manifest_path"].read_text(encoding="utf-8"))
    assert manifest_after_run2["plans"]["plan-mflux-reuse"]["status"] == "succeeded"
    assert manifest_after_run2["plans"]["plan-mflux-reuse"]["attempts"] == 2

    # Run 3: regenerate_assets=True must NOT skip the succeeded plan and invokes mflux once per scene.
    run3_rendered: list[ContentPlan] = []
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="src.rendering.local_runner"):
        exit_3 = run_render_local(
            plan_paths=[plan_file],
            manifest_path=local_env["manifest_path"],
            asset_provider="mflux",
            regenerate_assets=True,
            config=config,
            asset_root=local_env["assets_dir"],
            output_root=local_env["out_dir"],
            render_fn=_make_fake_renderer(recorded_plans=run3_rendered),
        )
    assert exit_3 == 0
    assert len(run3_rendered) == 1
    assert len(calls_file.read_text(encoding="utf-8").splitlines()) == 4
    scene_logs_run3 = [
        rec
        for rec in caplog.records
        if rec.name == "src.rendering.local_runner" and rec.scene_id is not None
    ]
    assert [rec.status for rec in scene_logs_run3] == ["asset_ready", "asset_ready"]

    manifest_after_run3 = json.loads(local_env["manifest_path"].read_text(encoding="utf-8"))
    assert manifest_after_run3["plans"]["plan-mflux-reuse"]["status"] == "succeeded"
    assert manifest_after_run3["plans"]["plan-mflux-reuse"]["attempts"] == 3

    mflux_dir = local_env["assets_dir"] / "mflux"
    assert not list(mflux_dir.glob("*_1.png"))
    assert not list(mflux_dir.glob("*.bak"))


def test_cli_passes_regenerate_assets_to_run_render_local(
    local_env: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Criterion 5: --regenerate-assets passes regenerate_assets=True to run_render_local."""
    plan_file = _write_plan_file(
        local_env["plans_dir"] / "cli_regen.json",
        _make_plan_dict(plan_id="plan-cli-regen", seed=7),
    )
    captured: list[dict[str, Any]] = []

    def _fake_run_render_local(**kwargs: Any) -> int:
        captured.append(kwargs)
        return 0

    monkeypatch.setattr(main, "get_config_instance", lambda: local_env["config"])
    monkeypatch.setattr("src.rendering.local_runner.run_render_local", _fake_run_render_local)

    with pytest.raises(SystemExit) as exc_true:
        main.main(["--render-local", "--plans", str(plan_file), "--regenerate-assets"])
    assert exc_true.value.code == 0
    assert captured[-1]["regenerate_assets"] is True

    with pytest.raises(SystemExit) as exc_false:
        main.main(["--render-local", "--plans", str(plan_file)])
    assert exc_false.value.code == 0
    assert captured[-1]["regenerate_assets"] is False


def test_paid_video_cli_flag(local_env, monkeypatch):
    with pytest.raises(SystemExit) as exc:
        main.main(["--allow-paid-video"])
    assert exc.value.code == 2
    captured = []
    monkeypatch.setattr(main, "get_config_instance", lambda: local_env["config"])
    monkeypatch.setattr("src.rendering.local_runner.run_render_local", lambda **kw: captured.append(kw) or 0)
    with pytest.raises(SystemExit) as exc:
        main.main(["--render-local", "--plans", "single.json", "--allow-paid-video"])
    assert exc.value.code == 0
    assert captured[0]["allow_paid_video"] is True


@pytest.mark.parametrize("source", ["local", "ai_video"])
def test_single_shot_runner_without_music_and_cached_video(local_env, monkeypatch, source):
    from unittest.mock import Mock
    from src.assets import AiVideoProvider, LocalAssetProvider, AssetProviderRegistry
    env = local_env
    for track in env["music_dir"].iterdir(): track.unlink()
    env["music_dir"].rmdir()
    monkeypatch.setenv("FAL_KEY", "fake-test-key")
    client = Mock()
    client.subscribe.return_value = {"video": {"url": "https://example.invalid/clip.mp4"}}
    provider = AiVideoProvider(env["assets_dir"], config=env["config"], fal_client=client,
        downloader=lambda url, path: path.write_bytes(b"mock-video"))
    monkeypatch.setattr(provider, "_probe_video", lambda *a: (1080, 1920, 10, True))
    monkeypatch.setattr(LocalAssetProvider, "_probe_video", lambda *a, **k: (1080, 1920, 10))
    (env["assets_dir"] / "single.mp4").write_bytes(b"mock-local-video")
    registry = AssetProviderRegistry({"ai_video": provider, "local": LocalAssetProvider(env["assets_dir"])})
    data = _make_plan_dict(asset_source=source)
    data.update(duration_sec=10, caption_style="edit", punchline_words=["OPEN", "THROTTLE."])
    data["scenes"] = [{**data["scenes"][0], "end_sec": 10, "duration_sec": 10,
        "asset_path": "single.mp4" if source == "local" else None}]
    path = _write_plan_file(env["plans_dir"] / "single.json", data)
    calls = []
    for attempt in range(2):
        assert run_render_local(plan_paths=[path], config=env["config"], registry=registry,
            allow_paid_video=attempt == 0, render_fn=_make_fake_renderer(recorded_plans=calls)) == 0
        (env["out_dir"] / (data["plan_id"] + ".mp4")).unlink()
    assert len(calls) == 2
    assert all(plan.music_path is None and plan.caption_style == "edit" for plan in calls)
    assert client.subscribe.call_count == (1 if source == "ai_video" else 0)
