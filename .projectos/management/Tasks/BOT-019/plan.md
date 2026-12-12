# Plan — BOT-019

## Instructions for the developer (manager)

<!-- RUN-0057 · plan · manager · 2026-12-05T13:12:52+00:00 -->

## Acceptance criteria

- [ ] `requirements.txt` pins `pydantic>=2.7,<3`.
- [ ] `src/content_plan/` (`__init__.py`, `models.py`, `schema.py`) implements strict Pydantic v2 `Scene` and `ContentPlan` models enforcing:
  - `language` in `("tr", "en")`, `duration_sec` in `[10.0, 15.0]` (finite), `fps == 30`, `width == 1080`, `height == 1920`, non-negative integer `seed` (rejecting `bool`), non-blank `plan_id`, `hook`, `caption`.
  - `2 <= len(scenes) <= 4`, unique non-blank `scene_id`s, each scene with `start_sec >= 0`, `end_sec > start_sec`, `duration_sec > 0`, `abs((end_sec - start_sec) - duration_sec) <= 1/30`, strictly ordered, non-overlapping, contiguous starting at `0.0`, and `sum(scene.duration_sec)` within `±1/30 s` of `ContentPlan.duration_sec`.
  - Validated `asset_source` (`mflux` | `local` | `ai_video`), `motion_preset` (`push_in` | `pull_out` | `pan_left` | `pan_right` | `parallax` | `static`), `transition` (`cut` | `fade` | `flash`), and `color_grade` presets; nullable `asset_path`, `on_screen_text`, `music_path`, `voiceover_text`, `voiceover_audio_path`, and `accessibility_description`.
  - Strict resolved path containment inside `asset_root` for `Scene.asset_path`, `ContentPlan.music_path`, and `ContentPlan.voiceover_audio_path` (blocking `../` traversal, external absolute paths, and symlink escapes outside `asset_root` with `ValidationError`).
  - Unknown/extra fields rejected (`extra="forbid"`).
- [ ] Deterministic Draft 2020-12 JSON Schema is exported to `renderer/schema/content_plan.schema.json`.
- [ ] `tests/unit/test_content_plan.py` passes covering valid `tr`/`en` plans (including Turkish Unicode), every timeline/field rejection rule, every path-traversal/external-absolute/symlink-escape rejection rule, and deterministic JSON Schema export matching `renderer/schema/content_plan.schema.json`.
- [ ] `python -m pytest -q tests` and `python -m compileall -q src` exit `0`.

---

## Implementation instructions

### 1. Pin Pydantic v2 in `requirements.txt`

Edit `requirements.txt` and add under `# Core dependencies` (after `boto3>=1.34.0`, line 4):

```text
pydantic>=2.7,<3
```

Do not add any other packages (no `jsonschema` dependency).

---

### 2. Create `src/content_plan/models.py`

Create `src/content_plan/models.py` using `from __future__ import annotations` and Pydantic v2 (`BaseModel`, `ConfigDict`, `Field`, `ValidationInfo`, `field_validator`, `model_validator`).

#### Constants and typed literals

- `FRAME_RATE: Literal[30] = 30`
- `VIDEO_WIDTH: Literal[1080] = 1080`
- `VIDEO_HEIGHT: Literal[1920] = 1920`
- `MIN_DURATION_SEC: float = 10.0`
- `MAX_DURATION_SEC: float = 15.0`
- `MIN_SCENES: int = 2`
- `MAX_SCENES: int = 4`
- `FRAME_TOLERANCE_SEC: float = 1.0 / 30.0`
- `_FLOAT_EPS: float = 1e-9`
- `Language = Literal["tr", "en"]`
- `AssetSource = Literal["mflux", "local", "ai_video"]`
- `MotionPreset = Literal["push_in", "pull_out", "pan_left", "pan_right", "parallax", "static"]`
- `Transition = Literal["cut", "fade", "flash"]`
- `ColorGrade = Literal["neutral", "high_contrast", "cinematic_dark", "warm_film", "cold_noir", "monochrome", "vibrant"]`

#### Path containment helper (`resolve_asset_root` & `validate_path_within_asset_root`)

Leverage `src.utils.paths.asset_root` (introduced in BOT-018) as the default when no explicit `asset_root` is passed in Pydantic validation context:

1. `_resolve_asset_root(info: ValidationInfo) -> Path`:
   - If `isinstance(info.context, dict)` and `info.context.get("asset_root") is not None`:
     `raw_root = Path(info.context["asset_root"]).expanduser()`
   - Else:
     `raw_root = get_default_asset_root().expanduser()` (imported from `src.utils.paths import asset_root as get_default_asset_root`).
   - Return `raw_root.resolve(strict=False)`.
   - Resolving both the root and candidate with `.resolve(strict=False)` ensures consistent canonicalization on macOS where `/var` is a symlink to `/private/var`.

2. `validate_path_within_asset_root(raw_path: str, root: Path) -> str`:
   - Reject `None` handling in the caller (only call when value is not `None`).
   - Reject empty or whitespace-only strings and strings containing `"\x00"` (raise `ValueError`).
   - Build `candidate_input = Path(raw_path).expanduser()`.
   - Explicitly reject any `".."` component in `candidate_input.parts` (blocks path traversal such as `../secret.png` or `a/../b.png`).
   - Combine with `root`: `candidate = candidate_input if candidate_input.is_absolute() else (root / candidate_input)`.
   - Resolve with `strict=False` inside a `try ... except (OSError, RuntimeError) as exc:` block (catching symlink loops or OS resolution errors and raising `ValueError`).
   - Verify `resolved.is_relative_to(root)` is `True`; if `False`, raise `ValueError` clearly stating the path resolves outside `asset_root`. (This catches external absolute paths like `/etc/passwd`, file symlinks pointing outside `asset_root`, symlinked parent directories pointing outside `asset_root`, and broken symlinks targeting outside `asset_root`.)
   - Also reject `resolved == root` (the root directory itself, e.g., `"."` or `str(root)`, is not a valid asset file path).
   - Return `raw_path` unchanged so relative paths remain portable across Macs per DEC-037.

#### `Scene` model

Configure `model_config = ConfigDict(extra="forbid", allow_inf_nan=False)`.

Fields:
- `scene_id: str = Field(..., min_length=1)` — validator rejects whitespace-only strings.
- `start_sec: float = Field(..., ge=0.0)`
- `end_sec: float = Field(..., gt=0.0)`
- `duration_sec: float = Field(..., gt=0.0)`
- `visual_prompt: str = Field(..., min_length=1)` — validator rejects whitespace-only strings.
- `negative_prompt: str = Field(default="")`
- `asset_source: AssetSource`
- `asset_path: Optional[str] = Field(default=None)` — field validator checks `validate_path_within_asset_root(value, _resolve_asset_root(info))` when `value is not None`.
- `motion_preset: MotionPreset`
- `transition: Transition`
- `color_grade: ColorGrade = Field(default="neutral")`
- `on_screen_text: Optional[str] = Field(default=None)`

`@model_validator(mode="after")` on `Scene`:
- Require `self.end_sec > self.start_sec` (raise `ValueError` otherwise).
- Require `abs((self.end_sec - self.start_sec) - self.duration_sec) <= FRAME_TOLERANCE_SEC + _FLOAT_EPS` (raise `ValueError` otherwise).

#### `ContentPlan` model

Configure `model_config = ConfigDict(extra="forbid", allow_inf_nan=False)`.

Fields:
- `plan_id: str = Field(..., min_length=1)` — validator rejects whitespace-only strings.
- `language: Language`
- `duration_sec: float = Field(..., ge=MIN_DURATION_SEC, le=MAX_DURATION_SEC)`
- `fps: Literal[30] = Field(default=30)`
- `width: Literal[1080] = Field(default=1080)`
- `height: Literal[1920] = Field(default=1920)`
- `seed: int = Field(..., ge=0)` — `@field_validator("seed", mode="before")` rejects `bool` instances (`if isinstance(v, bool): raise ValueError("seed must be an integer, not bool")`).
- `scenes: list[Scene] = Field(..., min_length=MIN_SCENES, max_length=MAX_SCENES)`
- `hook: str = Field(..., min_length=1)` — validator rejects whitespace-only strings.
- `caption: str = Field(..., min_length=1)` — validator rejects whitespace-only strings.
- `music_path: Optional[str] = Field(default=None)` — field validator enforces `validate_path_within_asset_root` when not `None`.
- `voiceover_text: Optional[str] = Field(default=None)`
- `voiceover_audio_path: Optional[str] = Field(default=None)` — field validator enforces `validate_path_within_asset_root` when not `None`.
- `accessibility_description: Optional[str] = Field(default=None)`

`@model_validator(mode="after")` on `ContentPlan`:
1. **Unique `scene_id`s**: collect seen `scene_id`s; raise `ValueError` on duplicate.
2. **Timeline start**: require `abs(self.scenes[0].start_sec) <= _FLOAT_EPS` (first scene must start at `0.0`).
3. **Ordering, non-overlap, and contiguity**: for each consecutive `(prev, curr)` in `zip(self.scenes, self.scenes[1:])`:
   - If `curr.start_sec < prev.start_sec`: raise `ValueError` (scenes out of order).
   - If `curr.start_sec < prev.end_sec - _FLOAT_EPS`: raise `ValueError` (overlapping scenes).
   - If `curr.start_sec - prev.end_sec > FRAME_TOLERANCE_SEC + _FLOAT_EPS`: raise `ValueError` (gap between scenes).
4. **Duration sum & end-time agreement**:
   - `total_scene_duration = sum(scene.duration_sec for scene in self.scenes)`
   - If `abs(total_scene_duration - self.duration_sec) > FRAME_TOLERANCE_SEC + _FLOAT_EPS`: raise `ValueError` stating the sum vs plan `duration_sec` exceeds `±1/30 s`.
   - If `abs(self.scenes[-1].end_sec - self.duration_sec) > FRAME_TOLERANCE_SEC + _FLOAT_EPS`: raise `ValueError` stating the final scene `end_sec` does not match `duration_sec` within `±1/30 s`.

Also add a small convenience classmethod on `ContentPlan`:
```python
@classmethod
def validate_with_asset_root(
    cls,
    data: Any,
    asset_root: Path | str,
) -> "ContentPlan":
    """Validate a plan dict/model while confining asset paths to ``asset_root``."""
    return cls.model_validate(data, context={"asset_root": Path(asset_root)})
```
(Pydantic v2 automatically forwards `context` to nested `Scene` validators during `ContentPlan.model_validate(..., context=...)` and `ContentPlan.model_validate_json(..., context=...)`.)

---

### 3. Create `src/content_plan/schema.py`

Create `src/content_plan/schema.py` providing deterministic Draft 2020-12 JSON Schema generation and export:

- `SCHEMA_DRAFT_2020_12 = "https://json-schema.org/draft/2020-12/schema"`
- `SCHEMA_ID = "https://shitpost-bot.local/schemas/content_plan.schema.json"`
- `DEFAULT_SCHEMA_PATH = Path(__file__).resolve().parents[2] / "renderer" / "schema" / "content_plan.schema.json"`
- `build_content_plan_schema() -> dict[str, Any]`:
  - Builds `schema = ContentPlan.model_json_schema(mode="validation")`.
  - Returns a dict containing `"$schema": SCHEMA_DRAFT_2020_12`, `"$id": SCHEMA_ID`, and all entries from `schema`.
- `render_content_plan_schema_json() -> str`:
  - Returns `json.dumps(build_content_plan_schema(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"`.
- `export_content_plan_schema(output_path: Optional[Path] = None) -> Path`:
  - `target = Path(output_path) if output_path is not None else DEFAULT_SCHEMA_PATH`
  - `target.parent.mkdir(parents=True, exist_ok=True)`
  - `target.write_text(render_content_plan_schema_json(), encoding="utf-8")`
  - Returns `target`.
- Provide an `if __name__ == "__main__":` CLI using `argparse` supporting optional `--output` (default `DEFAULT_SCHEMA_PATH`) so `python -m src.content_plan.schema` regenerates the file cleanly.

---

### 4. Create `src/content_plan/__init__.py`

Export the public API from `src/content_plan/__init__.py` with `__all__`:
- `AssetSource`, `ColorGrade`, `ContentPlan`, `FRAME_TOLERANCE_SEC`, `Language`, `MAX_DURATION_SEC`, `MAX_SCENES`, `MIN_DURATION_SEC`, `MIN_SCENES`, `MotionPreset`, `Scene`, `Transition`, `validate_path_within_asset_root`
- `DEFAULT_SCHEMA_PATH`, `SCHEMA_DRAFT_2020_12`, `build_content_plan_schema`, `export_content_plan_schema`, `render_content_plan_schema_json`

---

### 5. Export `renderer/schema/content_plan.schema.json`

Run `python -m src.content_plan.schema` (using the project's Python 3.12 interpreter) to generate `renderer/schema/content_plan.schema.json`. Do not hand-edit the generated file; verify it matches `render_content_plan_schema_json()` byte-for-byte.

---

### 6. Add comprehensive unit tests in `tests/unit/test_content_plan.py`

Follow the conventions in `tests/test_executables.py` and `tests/test_paths.py` (offline, `tmp_path` fixtures, no network, no global state mutation). Include tests for:

1. **Valid plans (`en` and `tr`)**:
   - Valid `en` 2-scene plan at `10.0` s and 4-scene plan at `15.0` s.
   - Valid `tr` 3-scene plan with Turkish Unicode (`ğüşiöçİĞÜŞÖÇ`) in `hook`, `caption`, `on_screen_text`, `voiceover_text`, and `accessibility_description`.
   - Valid plan with nullable fields (`asset_path`, `on_screen_text`, `music_path`, `voiceover_text`, `voiceover_audio_path`, `accessibility_description`) all set to `None`.
   - Valid plan with non-null relative paths inside `asset_root`, absolute paths inside `asset_root`, and an in-root symlink whose target stays inside `asset_root`.
   - Valid plan where scene durations sum within `±1/30 s` of `duration_sec` (e.g., `12.0` s plan with scenes summing to `12.0 + 1/30` and `12.0 - 1/30`).
   - All supported `asset_source`, `motion_preset`, `transition`, and `color_grade` values accepted.
   - `model_validate_json(..., context={"asset_root": ...})` round-trip succeeds.

2. **Field and timeline rejections (`pytest.raises(ValidationError)`)**:
   - Invalid `language` (e.g., `"de"`, `""`, `"TR"`).
   - Invalid `duration_sec`: `< 10.0` (e.g., `9.99`), `> 15.0` (e.g., `15.01`), `float("nan")`, `float("inf")`.
   - Invalid `fps` (e.g., `24`, `60`), `width` (e.g., `720`), `height` (e.g., `1280`).
   - Invalid `seed` (`-1`, `True`).
   - Scene count `< 2` (0 or 1 scene) and `> 4` (5 scenes).
   - Duplicate `scene_id` across scenes.
   - Blank/whitespace `plan_id`, `scene_id`, `visual_prompt`, `hook`, `caption`.
   - Non-positive scene durations (`0.0`, `-2.0`).
   - Scene `end_sec <= start_sec` or `abs((end_sec - start_sec) - duration_sec) > 1/30`.
   - First scene starting after `0.0` (e.g., `start_sec=0.5`).
   - Overlapping scenes (e.g., `[0.0, 6.0]` and `[5.5, 12.0]`).
   - Out-of-order scenes (e.g., `[6.0, 12.0]` followed by `[0.0, 6.0]`).
   - Gap between scenes exceeding `1/30 s` (e.g., `[0.0, 5.0]` followed by `[6.0, 12.0]`).
   - Scene duration sum mismatch `> 1/30 s` (e.g., `+0.05 s` and `-0.05 s` from `duration_sec`).
   - Invalid `asset_source`, `motion_preset`, `transition`, `color_grade`.
   - Unknown extra fields on both `ContentPlan` and `Scene` (e.g., `video_search_terms`).

3. **Path containment security rejections (`pytest.raises(ValidationError)`)**:
   - Relative `../` traversal on `Scene.asset_path`, `ContentPlan.music_path`, and `ContentPlan.voiceover_audio_path` (including nested `subdir/../../escape.png`).
   - External absolute paths (e.g., `/etc/passwd` and a real file in a sibling directory `tmp_path / "outside" / "file.png"`).
   - Symlink file inside `asset_root` pointing to a file outside `asset_root` (tested across `asset_path`, `music_path`, `voiceover_audio_path`).
   - Symlinked directory inside `asset_root` pointing outside `asset_root` (e.g., `escape_dir/image.png`).
   - Broken symlink inside `asset_root` pointing to a non-existent path outside `asset_root`.
   - Empty/whitespace path string, null byte `"\x00"` in path, and root directory itself (`"."` or `str(asset_root)`).
   - Default fallback to `src.utils.paths.asset_root` when no `context` is supplied.

4. **JSON Schema export tests**:
   - `render_content_plan_schema_json()` is deterministic across repeated calls.
   - `export_content_plan_schema(tmp_path / "schema.json")` writes valid UTF-8 JSON matching `render_content_plan_schema_json()`.
   - Checked-in `renderer/schema/content_plan.schema.json` exists, parses as valid JSON, and matches `render_content_plan_schema_json()` byte-for-byte.
   - Structural Draft 2020-12 checks: `$schema == "https://json-schema.org/draft/2020-12/schema"`, `additionalProperties is False` on root and `Scene`, `language.enum == ["tr", "en"]`, `duration_sec` bounds `[10.0, 15.0]`, `fps.const == 30`, `width.const == 1080`, `height.const == 1920`, `scenes` `minItems == 2` / `maxItems == 4`, all `$ref` entries resolve to `$defs`, and `Scene` enums match `AssetSource`, `MotionPreset`, `Transition`, and `ColorGrade`.

---

### 7. Verification commands to run and report

Run and record output in the structured `verification` field:
1. `python -m src.content_plan.schema` (verify exit 0 and `renderer/schema/content_plan.schema.json` created/up to date)
2. `python -m pytest -q tests/unit/test_content_plan.py`
3. `python -m pytest -q tests`
4. `python -m compileall -q src`

Do not modify any files under `.projectos/management/Tasks/`, `.projectos/management/Decisions/`, or `.projectos/management/Reports/`, and do not commit or push.

---

## Human follow-ups

- After merge/environment setup, run `.venv/bin/python -m pip install -r requirements.txt && .venv/bin/python -m pip check` on the local Python 3.12 venv to confirm `pydantic>=2.7,<3` resolves cleanly alongside existing dependencies (if the sandbox could not run `pip install`).
