---
task: BOT-019
run: RUN-0057
generated_at: 2026-12-05T13:28:25+00:00
---

# Verification Evidence — BOT-019

**Status:** Deterministic verification recorded below

## Acceptance criteria

- requirements.txt pins pydantic>=2.7,<3
- Unit tests in tests/unit/test_content_plan.py verify valid tr/en plans and reject invalid language, duration (<10.0 or >15.0), scene count (<2 or >4), overlapping/out-of-order scenes, duration sum mismatch (>1/30 s), and non-positive scene durations
- Unit tests verify path traversal (../), absolute paths outside asset_root, and symlink escapes outside asset_root raise ValidationError
- JSON Schema export produces deterministic valid JSON Schema at renderer/schema/content_plan.schema.json
- python -m pytest -q tests exits 0

## Deterministic verification (executed by Project OS)

| State | Command | Exit code | At |
|---|---|---|---|
| verification | `python3.12 -m venv .venv` | 0 | 2026-12-05T13:17:27+00:00 |
| verification | `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` | 0 | 2026-12-05T13:17:42+00:00 |
| verification | `.venv/bin/python -m pip check` | 0 | 2026-12-05T13:17:42+00:00 |
| verification | `bash -n install.sh` | 0 | 2026-12-05T13:17:42+00:00 |
| verification | `.venv/bin/python -m pytest -q` | 0 | 2026-12-05T13:17:44+00:00 |
| verification | `.venv/bin/python -m compileall -q src main.py` | 0 | 2026-12-05T13:17:44+00:00 |

## Agent-reported checks

- [x] requirements.txt pins pydantic>=2.7,<3 — Verified requirements.txt line 5 contains `pydantic>=2.7,<3` under `# Core dependencies`, with no other dependencies added. _(reported by implementation, not independently verified)_
- [x] JSON Schema export produces deterministic valid Draft 2020-12 JSON Schema at renderer/schema/content_plan.schema.json — Ran `uv run --offline --python 3.12 --with "pydantic>=2.7,<3" --with PyYAML python -m src.content_plan.schema` (exit 0, Python 3.12.15, Pydantic 2.14.4), generating `renderer/schema/content_plan.schema.json` (5139 bytes). Unit tests verify determinism, valid JSON, Draft 2020-12 structure, resolved `$ref`s, and byte-for-byte match with `render_content_plan_schema_json()`. _(reported by implementation, not independently verified)_
- [x] Unit tests in tests/unit/test_content_plan.py verify valid tr/en plans, timeline/field rejections, path-containment security rejections, and schema export — Ran `PYTHONPATH=. uv run --offline --python 3.12 --with "pydantic>=2.7,<3" --with pytest --with PyYAML python -m pytest -q --noconftest tests/unit/test_content_plan.py`: `90 passed, 1 warning in 0.21s` (exit 0). Also ran `tests/test_paths.py tests/test_executables.py tests/test_config_loader.py` with the same command: `41 passed, 1 warning in 0.06s` (exit 0). _(reported by implementation, not independently verified)_
- [x] python -m compileall -q src exits 0 — Ran `/opt/homebrew/bin/python3.12 -m compileall -q src`: exited 0 with no errors. _(reported by implementation, not independently verified)_
- [ ] Full python -m pytest -q tests suite in full project venv — Could not run full `python -m pytest -q tests` with `tests/conftest.py` inside the offline sandbox because `sqlalchemy`, `python-dotenv`, and other packages from `requirements.txt` are not present in the offline uv/pip cache and network access is disabled in the sandbox. All 90 new tests in `tests/unit/test_content_plan.py` and 41 non-DB existing tests passed offline; full suite remains for Project OS post-run verification outside the sandbox. _(reported by implementation, not independently verified)_
- [x] requirements.txt pins pydantic>=2.7,<3 — requirements.txt line 5: 'pydantic>=2.7,<3'. Installed version in .venv is 2.14.4. Project OS reported pip check exit 0. _(reported by acceptance, not independently verified)_
- [x] Unit tests verify valid tr/en plans — tests/unit/test_content_plan.py: test_valid_en_two_scene_min_duration_and_four_scene_max_duration (en, 10.0 s with 2 scenes and 15.0 s with 4 scenes) and test_valid_tr_three_scene_plan_with_turkish_unicode (tr, asserts the Unicode text is kept in hook, caption, on_screen_text, voiceover_text and accessibility_description). _(reported by acceptance, not independently verified)_
- [x] Unit tests reject invalid language — test_rejects_invalid_language is parametrised over de, '', TR, EN and fr, each expecting pytest.raises(ValidationError). Enforced by Language = Literal['tr','en'] in models.py. _(reported by acceptance, not independently verified)_
- [x] Unit tests reject duration <10.0 or >15.0 — test_rejects_invalid_duration_sec covers 9.99, 0.0, -1.0, 15.01, nan, inf and -inf. Enforced by Field(ge=10.0, le=15.0) plus allow_inf_nan=False. _(reported by acceptance, not independently verified)_
- [x] Unit tests reject scene count <2 or >4 — test_rejects_scene_count_below_min_or_above_max covers 0, 1 and 5 scenes. Enforced by Field(min_length=2, max_length=4). _(reported by acceptance, not independently verified)_
- [x] Unit tests reject overlapping/out-of-order scenes — test_rejects_overlapping_scenes (match='overlap') and test_rejects_out_of_order_scenes (reversed order, plus a third scene that jumps back, match='out of order'). Gaps are covered by test_rejects_gap_between_scenes_exceeding_one_frame. _(reported by acceptance, not independently verified)_
- [x] Unit tests reject duration sum mismatch >1/30 s — test_rejects_duration_sum_mismatch_exceeding_one_frame (±0.05, match='Sum of scene durations'). The boundary case is accepted by test_valid_plan_accepts_duration_sum_within_one_frame_tolerance (±1/30). _(reported by acceptance, not independently verified)_
- [x] Unit tests reject non-positive scene durations — test_rejects_non_positive_scene_duration covers 0.0 and -2.0. Enforced by Scene.duration_sec Field(gt=0.0). _(reported by acceptance, not independently verified)_
- [x] Unit tests: ../ traversal raises ValidationError — test_rejects_relative_parent_traversal covers 4 traversal patterns × 3 fields (scene.asset_path, music_path, voiceover_audio_path). _(reported by acceptance, not independently verified)_
- [x] Unit tests: absolute paths outside asset_root raise ValidationError — test_rejects_external_absolute_paths covers /etc/passwd and a real file in a sibling directory, for all 3 path fields. _(reported by acceptance, not independently verified)_
- [x] Unit tests: symlink escapes outside asset_root raise ValidationError — test_rejects_symlink_file_escape_outside_asset_root (3 fields), test_rejects_symlinked_directory_escape_outside_asset_root, test_rejects_broken_symlink_targeting_outside_asset_root and test_rejects_symlink_loop_inside_asset_root. An in-root symlink is accepted in test_valid_plan_accepts_relative_absolute_and_in_root_symlink_paths. _(reported by acceptance, not independently verified)_
- [x] JSON Schema export is deterministic and valid at renderer/schema/content_plan.schema.json — The file exists, and my inline check comparing it to render_content_plan_schema_json() returned True. Output uses sort_keys=True and indent=2 (schema.py:31-39). test_schema_render_is_deterministic and test_checked_in_schema_file_matches_rendered_output_byte_for_byte pass, and test_schema_draft_2020_12_structure_and_constraints checks $schema, $refs and the enums. jsonschema is not installed, so the file was not validated against the 2020-12 metaschema. By inspection it uses only standard 2020-12 keywords ($defs, const, exclusiveMinimum as a number). _(reported by acceptance, not independently verified)_
- [x] python -m pytest -q tests exits 0 — I ran `.venv/bin/python -m pytest -q -p no:cacheprovider tests` → '236 passed, 257 warnings in 0.64s', exit 0. Project OS's deterministic run of `pytest -q` also exited 0. _(reported by acceptance, not independently verified)_
- [x] requirements.txt pins pydantic>=2.7,<3 — Verified in requirements.txt line 5 ('pydantic>=2.7,<3'). Project OS deterministic verification ran `.venv/bin/python -m pip install -q --only-binary=:all: -r requirements.txt pytest` (exit 0) and `.venv/bin/python -m pip check` (exit 0). _(reported by evaluation, not independently verified)_
- [x] Unit tests in tests/unit/test_content_plan.py verify valid tr/en plans and reject invalid language, duration (<10.0 or >15.0), scene count (<2 or >4), overlapping/out-of-order scenes, duration sum mismatch (>1/30 s), and non-positive scene durations — Verified in tests/unit/test_content_plan.py: valid en/tr plans including Turkish Unicode (test_valid_en_two_scene_min_duration_and_four_scene_max_duration, test_valid_tr_three_scene_plan_with_turkish_unicode), plus rejection tests for invalid language (test_rejects_invalid_language), duration bounds and NaN/inf (test_rejects_invalid_duration_sec), scene count 0/1/5 (test_rejects_scene_count_below_min_or_above_max), overlapping/out-of-order/gapped scenes (test_rejects_overlapping_scenes, test_rejects_out_of_order_scenes, test_rejects_gap_between_scenes_exceeding_one_frame), duration sum mismatch >1/30 s (test_rejects_duration_sum_mismatch_exceeding_one_frame), and non-positive scene durations (test_rejects_non_positive_scene_duration). Passed under `.venv/bin/python -m pytest -q` (exit 0). _(reported by evaluation, not independently verified)_
- [x] Unit tests verify path traversal (../), absolute paths outside asset_root, and symlink escapes outside asset_root raise ValidationError — Verified in tests/unit/test_content_plan.py across scene.asset_path, music_path, and voiceover_audio_path: test_rejects_relative_parent_traversal, test_rejects_external_absolute_paths, test_rejects_symlink_file_escape_outside_asset_root, test_rejects_symlinked_directory_escape_outside_asset_root, test_rejects_broken_symlink_targeting_outside_asset_root, and test_rejects_symlink_loop_inside_asset_root, backed by validate_path_within_asset_root in src/content_plan/models.py:61-105. Passed under `.venv/bin/python -m pytest -q` (exit 0). _(reported by evaluation, not independently verified)_
- [x] JSON Schema export produces deterministic valid JSON Schema at renderer/schema/content_plan.schema.json — Verified renderer/schema/content_plan.schema.json exists with Draft 2020-12 $schema, $id, $defs.Scene, additionalProperties: false, language enum ['tr', 'en'], duration_sec [10.0, 15.0], fps 30, width 1080, height 1920, scenes 2..4, and all Scene enums. src/content_plan/schema.py renders with sort_keys=True and indent=2; test_schema_render_is_deterministic, test_export_content_plan_schema_writes_valid_utf8_json, test_checked_in_schema_file_matches_rendered_output_byte_for_byte, and test_schema_draft_2020_12_structure_and_constraints pass under pytest (exit 0). _(reported by evaluation, not independently verified)_
- [x] python -m pytest -q tests exits 0 — Project OS deterministic verification ran `.venv/bin/python -m pytest -q` (exit 0) and `.venv/bin/python -m compileall -q src main.py` (exit 0); QA acceptance review also recorded `.venv/bin/python -m pytest -q -p no:cacheprovider tests` passing with 236 passed (exit 0). _(reported by evaluation, not independently verified)_

## Human approval

- DEC-076: merge by tg:1685033650
