"""Deterministic Python adapter for Remotion rendering and FFmpeg audio mastering (BOT-024).

Validates a ``ContentPlan``, renders through the local Remotion project into a
staging file under ``output_root``, masters audio to -14 LUFS / <= -1.0 dBTP
with two-pass ``loudnorm`` capped to the frame-aligned plan duration while
losslessly copying video (``-c:v copy``),
enforces the T9 ``validate_reel`` hard quality gate, and atomically promotes
the final MP4 and deterministic metadata sidecar only on pass. Per DEC-042, a
local background music track is required for every local render.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import ValidationError

from src.content_plan.models import ContentPlan
from src.rendering.quality_gate import QualityGateResult, validate_reel
from src.utils.config_loader import Config
from src.utils.executables import ExecutableNotFoundError, resolve_executable
from src.utils.logger import get_logger
from src.utils.paths import asset_root as get_default_asset_root
from src.utils.paths import output_root as get_default_output_root

logger = get_logger(__name__)

MASTER_TARGET_LUFS: float = -14.0
MASTER_TRUE_PEAK_DBTP: float = -1.5
MASTER_LRA: float = 11.0
AUDIO_BITRATE: str = "192k"
AUDIO_SAMPLE_RATE: int = 48000

_FPS: int = 30
_SCHEMA_VERSION: int = 1
_STDERR_TAIL_LINES: int = 20
_PLAN_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
_JSON_OBJECT_RE = re.compile(r"\{[^{}]*\}")
_LOUDNORM_KEYS: tuple[str, ...] = (
    "input_i",
    "input_tp",
    "input_lra",
    "input_thresh",
    "target_offset",
)


class RenderError(RuntimeError):
    """Raised when plan validation, rendering, mastering, or staging fails."""

    def __init__(self, message: str, *, stderr_tail: str | None = None) -> None:
        super().__init__(message)
        self.stderr_tail = stderr_tail


class QualityGateError(RenderError):
    """Raised when a mastered reel fails the T9 hard quality gate."""

    def __init__(self, message: str, *, result: QualityGateResult) -> None:
        super().__init__(message)
        self.result = result


@dataclass(frozen=True)
class RenderResult:
    """Artifacts and measurements produced by a passing ``render_plan`` call."""

    video_path: Path
    metadata_path: Path
    metadata: dict[str, Any]
    gate: QualityGateResult


def _stderr_tail(stderr: str | bytes | None, max_lines: int = _STDERR_TAIL_LINES) -> str:
    """Return up to the last ``max_lines`` lines of captured stderr text."""
    if stderr is None:
        return ""
    text = stderr.decode("utf-8", errors="replace") if isinstance(stderr, bytes) else stderr
    stripped = text.strip()
    if not stripped:
        return ""
    return "\n".join(stripped.splitlines()[-max_lines:])


def _sec_to_frame(sec: float) -> int:
    """Convert non-negative seconds to an integer 30 fps frame index (half-up).

    Mirrors TypeScript ``Math.round(sec * 30)`` in ``renderer/src/lib/timeline.ts``.
    """
    return math.floor(sec * _FPS + 0.5)


def _scene_frame_ranges(plan: ContentPlan) -> list[tuple[int, int]]:
    """Compute contiguous 30 fps ``(start_frame, end_frame)`` ranges per scene."""
    total_frames = _sec_to_frame(plan.duration_sec)
    ranges: list[tuple[int, int]] = []
    last_idx = len(plan.scenes) - 1

    for idx, scene in enumerate(plan.scenes):
        start_frame = 0 if idx == 0 else ranges[idx - 1][1]
        end_frame = total_frames if idx == last_idx else _sec_to_frame(scene.end_sec)
        if end_frame - start_frame < 1:
            raise RenderError(
                f"Scene {scene.scene_id!r} resolves to fewer than 1 frame "
                f"({start_frame}..{end_frame})"
            )
        ranges.append((start_frame, end_frame))

    return ranges


def parse_loudnorm_json(stderr: str) -> dict[str, float]:
    """Parse the last FFmpeg loudnorm measurement JSON block from stderr.

    Extracts ``input_i``, ``input_tp``, ``input_lra``, ``input_thresh``, and
    ``target_offset`` as finite floats.

    Raises:
        RenderError: If no JSON block is present, any required key is missing,
            or any value is non-numeric or non-finite (for example ``-inf``).
    """
    matches = list(_JSON_OBJECT_RE.finditer(stderr))
    payload: dict[str, Any] | None = None
    for match in reversed(matches):
        try:
            candidate = json.loads(match.group(0))
        except json.JSONDecodeError:
            continue
        if isinstance(candidate, dict):
            payload = candidate
            break

    if payload is None:
        raise RenderError("FFmpeg loudnorm pass 1 did not emit a JSON measurement block")

    measured: dict[str, float] = {}
    for key in _LOUDNORM_KEYS:
        raw_value = payload.get(key)
        if raw_value is None or isinstance(raw_value, bool):
            raise RenderError(
                f"audio track is silent or unmeasurable (missing {key})"
            )
        try:
            numeric = float(raw_value)
        except (TypeError, ValueError) as exc:
            raise RenderError(
                f"audio track is silent or unmeasurable (invalid {key}={raw_value!r})"
            ) from exc
        if not math.isfinite(numeric):
            raise RenderError(
                f"audio track is silent or unmeasurable ({key}={raw_value!r})"
            )
        measured[key] = numeric

    return measured


def build_render_metadata(
    plan: ContentPlan,
    gate_metrics: dict[str, Any],
) -> dict[str, Any]:
    """Build deterministic sidecar metadata for a validated ``ContentPlan``.

    Contains no wall-clock timestamps, UUID tokens, or absolute/temporary paths.
    """
    canonical_plan_json = json.dumps(
        plan.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    plan_sha256 = hashlib.sha256(canonical_plan_json.encode("utf-8")).hexdigest()

    total_frames = _sec_to_frame(plan.duration_sec)
    frame_ranges = _scene_frame_ranges(plan)
    scenes_meta: list[dict[str, Any]] = [
        {
            "scene_id": scene.scene_id,
            "start_frame": start_frame,
            "end_frame": end_frame,
            "motion_preset": scene.motion_preset,
            "transition": scene.transition,
            "color_grade": scene.color_grade,
            "asset_path": scene.asset_path,
        }
        for scene, (start_frame, end_frame) in zip(plan.scenes, frame_ranges)
    ]

    return {
        "schema_version": _SCHEMA_VERSION,
        "plan_id": plan.plan_id,
        "seed": plan.seed,
        "plan_sha256": plan_sha256,
        "fps": plan.fps,
        "width": plan.width,
        "height": plan.height,
        "duration_sec": plan.duration_sec,
        "total_frames": total_frames,
        "scenes": scenes_meta,
        "audio_mastering": {
            "target_lufs": MASTER_TARGET_LUFS,
            "true_peak_dbtp": MASTER_TRUE_PEAK_DBTP,
            "lra": MASTER_LRA,
            "codec": "aac",
            "bitrate": AUDIO_BITRATE,
            "sample_rate": AUDIO_SAMPLE_RATE,
            "video": "copy",
        },
        "quality_gate": dict(gate_metrics),
        "video_file": f"{plan.plan_id}.mp4",
    }


def _resolve_media_path(raw_path: str, resolved_asset_root: Path, field_name: str) -> str:
    """Verify a media path exists inside ``resolved_asset_root`` and return relative POSIX path."""
    candidate = Path(raw_path).expanduser()
    try:
        resolved = (
            candidate.resolve()
            if candidate.is_absolute()
            else (resolved_asset_root / candidate).resolve()
        )
        is_file = resolved.is_file()
    except (OSError, RuntimeError) as exc:
        raise RenderError(f"Failed to resolve {field_name} {raw_path!r}: {exc}") from exc

    if not resolved.is_relative_to(resolved_asset_root) or resolved == resolved_asset_root:
        raise RenderError(
            f"{field_name} {raw_path!r} resolves outside asset_root {str(resolved_asset_root)!r}"
        )
    if not is_file:
        raise RenderError(
            f"{field_name} does not exist or is not a file: {raw_path!r}"
        )
    return resolved.relative_to(resolved_asset_root).as_posix()


VIDEO_EXTENSIONS = frozenset({".mp4", ".mov", ".m4v", ".webm", ".mkv"})


def is_single_shot_video_plan(plan: ContentPlan) -> bool:
    return (len(plan.scenes) == 1 and plan.scenes[0].asset_source in ("ai_video", "local")
            and plan.scenes[0].asset_path is not None
            and Path(plan.scenes[0].asset_path).suffix.lower() in VIDEO_EXTENSIONS)


def _probe_has_audio_stream(video_path: Path, config: Config | None) -> bool:
    try:
        result = subprocess.run(
            [resolve_executable("ffprobe", config), "-v", "error", "-show_streams",
             "-print_format", "json", str(video_path)],
            capture_output=True, text=True, timeout=30, check=False, shell=False,
        )
        if result.returncode != 0:
            raise ValueError("ffprobe failed")
        data = json.loads(result.stdout)
        streams = data.get("streams")
        if not isinstance(streams, list):
            raise ValueError("ffprobe returned invalid streams")
        return any(isinstance(stream, dict) and stream.get("codec_type") == "audio" for stream in streams)
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError, ExecutableNotFoundError) as exc:
        raise RenderError(f"Failed to probe embedded audio: {exc}") from exc


def _validate_and_normalize_plan(
    plan: ContentPlan | dict[str, Any],
    resolved_asset_root: Path,
    config: Config | None = None,
) -> tuple[ContentPlan, dict[str, Any]]:
    """Validate paths and DEC-042 / DEC-130 music or embedded-audio eligibility."""
    raw_data = plan.model_dump() if isinstance(plan, ContentPlan) else plan
    try:
        validated = ContentPlan.validate_with_asset_root(raw_data, resolved_asset_root)
    except ValidationError as exc:
        raise RenderError(f"Invalid ContentPlan: {exc}") from exc

    if not _PLAN_ID_RE.fullmatch(validated.plan_id):
        raise RenderError(
            f"Invalid plan_id {validated.plan_id!r}: "
            "must match ^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$"
        )

    if validated.music_path is None and not is_single_shot_video_plan(validated):
        raise RenderError("music_path is required for local renders (DEC-042)")

    props_plan = validated.model_dump(mode="json")
    if validated.music_path is not None:
        props_plan["music_path"] = _resolve_media_path(
            validated.music_path, resolved_asset_root, "music_path"
        )

    if validated.voiceover_audio_path is not None:
        props_plan["voiceover_audio_path"] = _resolve_media_path(
            validated.voiceover_audio_path,
            resolved_asset_root,
            "voiceover_audio_path",
        )

    for scene, scene_dict in zip(validated.scenes, props_plan["scenes"]):
        if scene.asset_path is None:
            raise RenderError(f"Scene {scene.scene_id!r} is missing asset_path")
        scene_dict["asset_path"] = _resolve_media_path(
            scene.asset_path,
            resolved_asset_root,
            f"scene {scene.scene_id!r} asset_path",
        )

    normalized_plan = ContentPlan.validate_with_asset_root(props_plan, resolved_asset_root)
    if normalized_plan.music_path is None:
        if not _probe_has_audio_stream(resolved_asset_root / normalized_plan.scenes[0].asset_path, config):
            raise RenderError("Single-shot video asset has no embedded audio stream; provide music_path or a video with audio (DEC-130)")
    _scene_frame_ranges(normalized_plan)
    return normalized_plan, props_plan


def _invoke_remotion(
    *,
    renderer_dir: Path,
    asset_root: Path,
    props_path: Path,
    staging_render: Path,
    config: Config | None,
    timeout_s: float,
) -> None:
    """Invoke the Remotion CLI to render ``Reel`` into ``staging_render``."""
    cli_js = renderer_dir / "node_modules" / "@remotion" / "cli" / "remotion-cli.js"
    try:
        if cli_js.is_file():
            prefix_argv = [resolve_executable("node", config), str(cli_js)]
        else:
            prefix_argv = [resolve_executable("npx", config), "remotion"]
    except (ExecutableNotFoundError, OSError) as exc:
        raise RenderError(f"Remotion runtime not available: {exc}") from exc

    argv = [
        *prefix_argv,
        "render",
        "src/index.ts",
        "Reel",
        str(staging_render),
        f"--props={props_path}",
        f"--public-dir={asset_root}",
        "--codec=h264",
        "--pixel-format=yuv420p",
        "--color-space=bt709",
        "--audio-codec=aac",
        "--enforce-audio-track",
    ]

    try:
        proc = subprocess.run(
            argv,
            cwd=renderer_dir,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        tail = _stderr_tail(exc.stderr)
        detail = f": {tail}" if tail else ""
        raise RenderError(
            f"Remotion render timed out after {timeout_s}s{detail}",
            stderr_tail=tail or None,
        ) from exc
    except OSError as exc:
        raise RenderError(f"Failed to execute Remotion renderer: {exc}") from exc

    if proc.returncode != 0:
        tail = _stderr_tail(proc.stderr)
        detail = f": {tail}" if tail else ""
        raise RenderError(
            f"Remotion render failed with exit code {proc.returncode}{detail}",
            stderr_tail=tail or None,
        )

    try:
        render_size = staging_render.stat().st_size if staging_render.is_file() else 0
    except OSError as exc:
        raise RenderError(
            f"Failed to inspect rendered staging file {staging_render.name}: {exc}"
        ) from exc
    if render_size == 0:
        tail = _stderr_tail(proc.stderr)
        detail = f": {tail}" if tail else ""
        raise RenderError(
            f"Remotion render produced missing or empty file {staging_render.name}{detail}",
            stderr_tail=tail or None,
        )


def _master_audio(
    *,
    staging_render: Path,
    staging_mastered: Path,
    config: Config | None,
    timeout_s: float,
    duration_sec: float,
) -> None:
    """Master with two-pass loudnorm and lossless video copy, capped to duration_sec."""
    try:
        ffmpeg = resolve_executable("ffmpeg", config)
    except ExecutableNotFoundError as exc:
        raise RenderError(f"FFmpeg executable not available: {exc}") from exc

    pass1_filter = (
        f"loudnorm=I={MASTER_TARGET_LUFS:.1f}"
        f":TP={MASTER_TRUE_PEAK_DBTP:.1f}"
        f":LRA={MASTER_LRA:.1f}"
        ":print_format=json"
    )
    pass1_argv = [
        ffmpeg,
        "-hide_banner",
        "-nostats",
        "-t",
        f"{duration_sec:.6f}",
        "-i",
        str(staging_render),
        "-map",
        "0:a:0",
        "-af",
        pass1_filter,
        "-f",
        "null",
        "-",
    ]

    try:
        pass1 = subprocess.run(
            pass1_argv,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        tail = _stderr_tail(exc.stderr)
        detail = f": {tail}" if tail else ""
        raise RenderError(
            f"FFmpeg loudnorm pass 1 timed out after {timeout_s}s{detail}",
            stderr_tail=tail or None,
        ) from exc
    except OSError as exc:
        raise RenderError(f"Failed to execute FFmpeg loudnorm pass 1: {exc}") from exc

    if pass1.returncode != 0:
        tail = _stderr_tail(pass1.stderr)
        detail = f": {tail}" if tail else ""
        raise RenderError(
            f"FFmpeg loudnorm pass 1 failed with exit code {pass1.returncode}{detail}",
            stderr_tail=tail or None,
        )

    measured = parse_loudnorm_json(pass1.stderr or "")

    pass2_filter = (
        f"loudnorm=I={MASTER_TARGET_LUFS:.1f}"
        f":TP={MASTER_TRUE_PEAK_DBTP:.1f}"
        f":LRA={MASTER_LRA:.1f}"
        f":measured_I={measured['input_i']:.2f}"
        f":measured_TP={measured['input_tp']:.2f}"
        f":measured_LRA={measured['input_lra']:.2f}"
        f":measured_thresh={measured['input_thresh']:.2f}"
        f":offset={measured['target_offset']:.2f}"
        ":linear=true:print_format=summary"
    )
    pass2_argv = [
        ffmpeg,
        "-hide_banner",
        "-nostats",
        "-y",
        "-t",
        f"{duration_sec:.6f}",
        "-i",
        str(staging_render),
        "-map",
        "0:v:0",
        "-map",
        "0:a:0",
        "-c:v",
        "copy",
        "-af",
        pass2_filter,
        "-ar",
        str(AUDIO_SAMPLE_RATE),
        "-c:a",
        "aac",
        "-b:a",
        AUDIO_BITRATE,
        "-movflags",
        "+faststart",
        "-t",
        f"{duration_sec:.6f}",
        str(staging_mastered),
    ]

    try:
        pass2 = subprocess.run(
            pass2_argv,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        tail = _stderr_tail(exc.stderr)
        detail = f": {tail}" if tail else ""
        raise RenderError(
            f"FFmpeg loudnorm pass 2 timed out after {timeout_s}s{detail}",
            stderr_tail=tail or None,
        ) from exc
    except OSError as exc:
        raise RenderError(f"Failed to execute FFmpeg loudnorm pass 2: {exc}") from exc

    if pass2.returncode != 0:
        tail = _stderr_tail(pass2.stderr)
        detail = f": {tail}" if tail else ""
        raise RenderError(
            f"FFmpeg loudnorm pass 2 failed with exit code {pass2.returncode}{detail}",
            stderr_tail=tail or None,
        )

    try:
        mastered_size = staging_mastered.stat().st_size if staging_mastered.is_file() else 0
    except OSError as exc:
        raise RenderError(
            f"Failed to inspect mastered staging file {staging_mastered.name}: {exc}"
        ) from exc
    if mastered_size == 0:
        tail = _stderr_tail(pass2.stderr)
        detail = f": {tail}" if tail else ""
        raise RenderError(
            f"FFmpeg loudnorm pass 2 produced missing or empty file {staging_mastered.name}{detail}",
            stderr_tail=tail or None,
        )


def _cleanup_staging_files(
    staging_files: tuple[Path, ...],
    *,
    plan_id: str,
    active_exc: BaseException | None = None,
) -> list[tuple[Path, OSError]]:
    """Best-effort removal of every staging artifact without masking active errors."""
    failures: list[tuple[Path, OSError]] = []
    for path in staging_files:
        try:
            path.unlink(missing_ok=True)
        except OSError as exc:
            failures.append((path, exc))
            logger.warning(
                "Failed to clean up staging artifact %s for plan %s: %s",
                path.name,
                plan_id,
                exc,
            )
            if active_exc is not None:
                active_exc.add_note(
                    f"Failed to clean up staging artifact {path.name}: {exc}"
                )
    return failures


def render_plan(
    plan: ContentPlan | dict[str, Any],
    *,
    config: Config | None = None,
    asset_root: Path | None = None,
    output_root: Path | None = None,
    renderer_dir: Path | None = None,
    captions: list[dict[str, Any]] | None = None,
    render_timeout_s: float = 900,
    ffmpeg_timeout_s: float = 300,
) -> RenderResult:
    """Render, master, quality-gate, and atomically promote a ``ContentPlan``."""
    try:
        resolved_renderer_dir = (
            Path(renderer_dir)
            if renderer_dir is not None
            else Path(__file__).resolve().parents[2] / "renderer"
        ).expanduser().resolve()
        resolved_asset_root = (
            Path(asset_root) if asset_root is not None else get_default_asset_root(config)
        ).expanduser().resolve()
        resolved_output_root = (
            Path(output_root) if output_root is not None else get_default_output_root(config)
        ).expanduser().resolve()
    except (OSError, RuntimeError) as exc:
        err = RenderError(f"Failed to resolve render paths: {exc}")
        logger.error("Render path resolution failed: %s", err)
        raise err from exc

    try:
        normalized_plan, props_plan = _validate_and_normalize_plan(plan, resolved_asset_root, config=config)
    except RenderError as exc:
        logger.error("Plan pre-flight validation failed: %s", exc)
        raise

    try:
        resolved_output_root.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        err = RenderError(
            f"Failed to create output directory {resolved_output_root}: {exc}"
        )
        logger.error("Render failed for plan %s: %s", normalized_plan.plan_id, err)
        raise err from exc

    token = uuid4().hex
    prefix = f".tmp_{normalized_plan.plan_id}_{token}"
    staging_props = resolved_output_root / f"{prefix}.props.json"
    staging_render = resolved_output_root / f"{prefix}.render.mp4"
    staging_mastered = resolved_output_root / f"{prefix}.mastered.mp4"
    staging_sidecar = resolved_output_root / f"{prefix}.render.json"
    staging_files = (staging_props, staging_render, staging_mastered, staging_sidecar)

    final_video = resolved_output_root / f"{normalized_plan.plan_id}.mp4"
    final_metadata = resolved_output_root / f"{normalized_plan.plan_id}.render.json"

    active_exc: BaseException | None = None
    try:
        props_payload: dict[str, Any] = {
            "plan": props_plan,
            # Always send captions: Remotion merges input props over the
            # composition's fixture defaultProps, so omitting the key would
            # render the smoke-fixture captions into real reels.
            "captions": captions or [],
        }
        try:
            staging_props.write_text(
                json.dumps(props_payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            raise RenderError(
                f"Failed to write staging props {staging_props.name}: {exc}"
            ) from exc

        _invoke_remotion(
            renderer_dir=resolved_renderer_dir,
            asset_root=resolved_asset_root,
            props_path=staging_props,
            staging_render=staging_render,
            config=config,
            timeout_s=render_timeout_s,
        )

        _master_audio(
            staging_render=staging_render,
            staging_mastered=staging_mastered,
            config=config,
            timeout_s=ffmpeg_timeout_s,
            duration_sec=_sec_to_frame(normalized_plan.duration_sec) / _FPS,
        )

        gate = validate_reel(
            staging_mastered,
            normalized_plan.duration_sec,
            config=config,
        )
        if not gate.passed:
            raise QualityGateError(
                f"quality gate failed: {'; '.join(gate.violations)}",
                result=gate,
            )

        metadata = build_render_metadata(normalized_plan, gate.metrics)
        try:
            staging_sidecar.write_text(
                json.dumps(metadata, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            raise RenderError(
                f"Failed to write staging render metadata {staging_sidecar.name}: {exc}"
            ) from exc

        try:
            os.replace(staging_mastered, final_video)
        except OSError as exc:
            raise RenderError(
                f"Failed to promote rendered video {final_video.name}: {exc}"
            ) from exc

        try:
            os.replace(staging_sidecar, final_metadata)
        except OSError as exc:
            try:
                final_video.unlink(missing_ok=True)
            except OSError as rollback_exc:
                logger.warning(
                    "Failed to roll back promoted video %s after metadata promotion error: %s",
                    final_video.name,
                    rollback_exc,
                )
            raise RenderError(
                f"Failed to promote render metadata {final_metadata.name}: {exc}"
            ) from exc

        logger.info(
            "Rendered and promoted plan %s -> %s (metadata: %s)",
            normalized_plan.plan_id,
            final_video.name,
            final_metadata.name,
        )
        return RenderResult(
            video_path=final_video,
            metadata_path=final_metadata,
            metadata=metadata,
            gate=gate,
        )
    except RenderError as exc:
        active_exc = exc
        logger.error("Render failed for plan %s: %s", normalized_plan.plan_id, exc)
        raise
    except BaseException as exc:
        active_exc = exc
        raise
    finally:
        _cleanup_staging_files(
            staging_files,
            plan_id=normalized_plan.plan_id,
            active_exc=active_exc,
        )
