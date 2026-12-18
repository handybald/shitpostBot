#!/usr/bin/env python3
"""Offline side-by-side evaluation of line-derived scene image prompts (BOT-036).

Fully offline: no network, no Gemini, no fal/ai_video, no mflux subprocess and
no config loading for providers. Each fixture in ``tests/fixtures/scene_prompts``
holds ``{"theme": ..., "response": <multi-scene Gemini JSON response>}``. The
response is run through the real ``GeminiContentGenerator`` with a fake client
and the fixture's fixed ``seed`` / ``plan_id``; the final mflux prompts are then
computed with the pure ``apply_no_text_guard`` defaults. Output is a Markdown
table per plan, byte-identical across runs.

Usage:
    python scripts/eval_scene_prompts.py                       # print to stdout
    python scripts/eval_scene_prompts.py --output eval.md
    python scripts/eval_scene_prompts.py --write-plans /tmp/eval-plans

Rendering the images locally (human step, needs mflux weights; not run here):
    python scripts/eval_scene_prompts.py --write-plans /tmp/eval-plans
    python main.py --render-local --plans /tmp/eval-plans/*.json --asset-provider mflux
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any, Optional, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.content_plan.image_prompts import apply_no_text_guard  # noqa: E402
from src.content_plan.models import ContentPlan  # noqa: E402
from src.services.gemini_content_generator import GeminiContentGenerator  # noqa: E402

DEFAULT_FIXTURES = REPO_ROOT / "tests" / "fixtures" / "scene_prompts"


class _FixtureResponse:
    def __init__(self, text: str) -> None:
        self.text = text


class _FixtureModels:
    def __init__(self, text: str) -> None:
        self._text = text

    def generate_content(self, *, model: str, contents: str, config: Any = None) -> Any:
        return _FixtureResponse(self._text)


class _FixtureClient:
    """Fake Gemini client that always returns one fixture response."""

    def __init__(self, response: dict[str, Any]) -> None:
        self.models = _FixtureModels(json.dumps(response, ensure_ascii=False))


def _cell(value: Optional[str]) -> str:
    return (value or "").replace("|", "\\|").replace("\n", " ")


def load_fixtures(fixtures_dir: Path) -> list[tuple[str, dict[str, Any]]]:
    paths = sorted(fixtures_dir.glob("*.json"))
    if not paths:
        raise SystemExit(f"No fixture JSON files found in {fixtures_dir}")
    fixtures = []
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        fixtures.append((data["theme"], data["response"]))
    return fixtures


def build_plan(theme: str, response: dict[str, Any], asset_root: Path) -> ContentPlan:
    generator = GeminiContentGenerator(
        client=_FixtureClient(response), asset_root=asset_root, max_retries=1
    )
    return generator.generate_content_plan(
        theme=theme,
        language=response["language"],
        seed=response["seed"],
        plan_id=response["plan_id"],
        target_duration_sec=response["duration_sec"],
        scene_count=len(response["scenes"]),
    )


def render_markdown(theme: str, plan: ContentPlan) -> str:
    anchor = plan.visual_anchor
    anchor_text = (
        f"subject: {anchor.subject}; palette: {anchor.palette}; "
        f"lighting: {anchor.lighting}; style: {anchor.style}"
        if anchor is not None
        else "(none)"
    )
    lines = [
        f"## {plan.plan_id}",
        "",
        f"- plan_id: `{plan.plan_id}`",
        f"- seed: {plan.seed}",
        f"- theme: {theme}",
        f"- language: {plan.language}",
        f"- anchor: {_cell(anchor_text)}",
        "",
        "| plan_id | seed | scene_id | on_screen_text | final mflux prompt | final negative prompt |",
        "|---|---|---|---|---|---|",
    ]
    for scene in plan.scenes:
        prompt, negative = apply_no_text_guard(scene.visual_prompt, scene.negative_prompt)
        lines.append(
            f"| {_cell(plan.plan_id)} | {plan.seed} | {_cell(scene.scene_id)} | "
            f"{_cell(scene.on_screen_text)} | {_cell(prompt)} | {_cell(negative)} |"
        )
    return "\n".join(lines) + "\n"


def run(fixtures_dir: Path, write_plans: Optional[Path] = None) -> str:
    sections = ["# BOT-036 scene prompt evaluation (offline)", ""]
    with tempfile.TemporaryDirectory(prefix="eval-scene-prompts-") as tmp:
        for theme, response in load_fixtures(fixtures_dir):
            plan = build_plan(theme, response, Path(tmp))
            sections.append(render_markdown(theme, plan))
            if write_plans is not None:
                write_plans.mkdir(parents=True, exist_ok=True)
                (write_plans / f"{plan.plan_id}.json").write_text(
                    plan.model_dump_json(indent=2) + "\n", encoding="utf-8"
                )
    return "\n".join(sections)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES)
    parser.add_argument("--output", type=Path, default=None, help="default: stdout")
    parser.add_argument(
        "--write-plans",
        type=Path,
        default=None,
        help="also write each validated ContentPlan JSON here (for a manual mflux render)",
    )
    args = parser.parse_args(argv)
    report = run(args.fixtures, args.write_plans)
    if args.output is None:
        sys.stdout.write(report)
    else:
        args.output.write_text(report, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
