"""Deterministic Draft 2020-12 JSON Schema export for ContentPlan (BOT-019)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Optional

from src.content_plan.models import ContentPlan

SCHEMA_DRAFT_2020_12 = "https://json-schema.org/draft/2020-12/schema"
SCHEMA_ID = "https://shitpost-bot.local/schemas/content_plan.schema.json"
DEFAULT_SCHEMA_PATH = (
    Path(__file__).resolve().parents[2] / "renderer" / "schema" / "content_plan.schema.json"
)


def build_content_plan_schema() -> dict[str, Any]:
    """Build the Draft 2020-12 validation JSON Schema dict for ``ContentPlan``."""
    generated = ContentPlan.model_json_schema(mode="validation")
    return {
        "$schema": SCHEMA_DRAFT_2020_12,
        "$id": SCHEMA_ID,
        **generated,
    }


def render_content_plan_schema_json() -> str:
    """Render ``ContentPlan`` JSON Schema as deterministic, formatted UTF-8 JSON."""
    return (
        json.dumps(
            build_content_plan_schema(),
            indent=2,
            sort_keys=True,
            ensure_ascii=False,
        )
        + "\n"
    )


def export_content_plan_schema(output_path: Optional[Path] = None) -> Path:
    """Write deterministic ``ContentPlan`` JSON Schema to ``output_path``."""
    target = Path(output_path) if output_path is not None else DEFAULT_SCHEMA_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_content_plan_schema_json(), encoding="utf-8")
    return target


def _parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export ContentPlan Draft 2020-12 JSON Schema for the Remotion renderer."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_SCHEMA_PATH,
        help="Destination path for the exported JSON Schema file.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    args = _parse_args(argv)
    target = export_content_plan_schema(args.output)
    print(f"Exported ContentPlan JSON Schema to {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
