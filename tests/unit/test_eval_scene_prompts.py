"""Offline BOT-036 scene prompt evaluation script is reproducible and complete."""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

from src.content_plan.image_prompts import DEFAULT_NO_TEXT_POSITIVE

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "eval_scene_prompts.py"
FIXTURES = REPO_ROOT / "tests" / "fixtures" / "scene_prompts"


def _load_script():
    spec = importlib.util.spec_from_file_location("eval_scene_prompts", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_eval_is_byte_identical_offline_and_covers_five_plans(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _no_subprocess(*args, **kwargs):  # pragma: no cover - must not be called
        raise AssertionError("eval script must not spawn subprocesses (no mflux)")

    monkeypatch.setattr(subprocess, "run", _no_subprocess)
    monkeypatch.setattr(subprocess, "Popen", _no_subprocess)
    module = _load_script()

    first, second = tmp_path / "a.md", tmp_path / "b.md"
    assert module.main(["--output", str(first)]) == 0
    assert module.main(["--output", str(second)]) == 0
    assert first.read_bytes() == second.read_bytes()

    report = first.read_text(encoding="utf-8")
    fixtures = sorted(FIXTURES.glob("*.json"))
    assert len(fixtures) == 5
    languages = set()
    for path in fixtures:
        data = json.loads(path.read_text(encoding="utf-8"))
        response = data["response"]
        languages.add(response["language"])
        assert f"## {response['plan_id']}" in report
        assert f"- seed: {response['seed']}" in report
        assert f"- theme: {data['theme']}" in report
        for scene in response["scenes"]:
            assert scene["on_screen_text"] in report
        anchor_subject = response["visual_anchor"]["subject"]
        rows = [
            line
            for line in report.splitlines()
            if line.startswith(f"| {response['plan_id']} |")
        ]
        assert len(rows) == len(response["scenes"])
        for row in rows:
            final_prompt = row.split(" | ")[4]
            assert f"Recurring subject: {anchor_subject}." in final_prompt
            assert final_prompt.endswith(DEFAULT_NO_TEXT_POSITIVE)
            assert "typography" in row.split(" | ")[5]
    assert languages == {"en", "tr"}
    assert report.count("## eval-") == 5
    assert "stoic_philosophy" in report


def test_eval_can_write_validated_plans(tmp_path: Path) -> None:
    module = _load_script()
    out_dir = tmp_path / "plans"
    assert module.main(["--output", str(tmp_path / "r.md"), "--write-plans", str(out_dir)]) == 0
    written = sorted(path.name for path in out_dir.glob("*.json"))
    assert len(written) == 5
    from src.content_plan.models import ContentPlan

    for path in out_dir.glob("*.json"):
        plan = ContentPlan.model_validate_json(path.read_text(encoding="utf-8"))
        assert plan.visual_anchor is not None
