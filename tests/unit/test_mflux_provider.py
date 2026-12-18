"""Offline mflux contract tests using real subprocesses and synthetic PNGs."""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from src.assets import (
    AssetProvider,
    AssetProviderRegistry,
    AssetValidationError,
    MFluxExecutionError,
    MFluxImageProvider,
    MFluxModelWeightsError,
    create_default_registry,
)
from src.content_plan.image_prompts import (
    DEFAULT_NO_TEXT_NEGATIVE,
    DEFAULT_NO_TEXT_POSITIVE,
)
from src.utils.config_loader import CONFIG_PATH, Config, load_config
from src.utils.executables import ExecutableNotFoundError
from tests.unit.test_asset_providers import _make_plan, _make_scene, _write_png


@pytest.fixture
def fake_bin(tmp_path):
    """A stdlib-only child process: no model libraries or network access."""

    def make(body="", *, render=True):
        path = tmp_path / "fake-mflux"
        path.write_text(
            f"#!{sys.executable}\n"
            + """import json, os, struct, sys, time, zlib
from pathlib import Path
assert os.environ.get('HF_HUB_OFFLINE') == '1'
assert os.environ.get('TRANSFORMERS_OFFLINE') == '1'
args = sys.argv[1:]
Path(__file__).with_suffix('.argv').write_text(json.dumps(args))
def arg(name):
    return args[args.index(name) + 1]
out = Path(arg('--output'))
"""
            + body
            + (
                """
w, h = int(arg('--width')), int(arg('--height'))
def chunk(kind, data):
    return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
out.write_bytes(b'\\x89PNG\\r\\n\\x1a\\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                + chunk(b'IDAT', zlib.compress((b'\\x00' + b'\\x00\\x00\\x00' * w) * h)) + chunk(b'IEND', b''))
"""
                if render
                else ""
            ),
            encoding="utf-8",
        )
        path.chmod(0o755)
        return path

    return make


def provider(tmp_path, binary, **overrides):
    return MFluxImageProvider(
        tmp_path / "assets",
        config=Config({"tools": {"mflux_bin": str(binary)}}),
        **overrides,
    )


def test_defaults_and_environment(monkeypatch, caplog, tmp_path):
    # Supply unrelated required config variables; no real credentials are read.
    for name in re.findall(r"\$\{([^}:]+)\}", CONFIG_PATH.read_text()):
        monkeypatch.setenv(name, "123")
    for name in re.findall(r"\$\{(MFLUX_[^}:]+)", CONFIG_PATH.read_text()):
        monkeypatch.delenv(name, raising=False)
    with caplog.at_level(logging.WARNING, logger="src.utils.config_loader"):
        data = load_config()
    expected = dict(
        model="schnell",
        quantize=4,
        steps=4,
        width=1080,
        height=1920,
        output_subdir="mflux",
        model_path="",
        timeout_sec=600,
        forbid_text="true",
    )
    assert data["assets"]["mflux"] == expected
    assert not caplog.records
    p = MFluxImageProvider(tmp_path, config=Config({}))
    assert isinstance(p, AssetProvider) and p.name == "mflux"
    for key, value in expected.items():
        if key == "forbid_text":
            value = True
        assert getattr(p, "_" + key) == (None if key == "model_path" else value)
    for name, value in [("MODEL", "dev"), ("QUANTIZE", "8"), ("STEPS", "20")]:
        monkeypatch.setenv("MFLUX_" + name, value)
    cfg = Config(load_config())
    monkeypatch.setattr("src.assets.mflux_provider.get_config_instance", lambda: cfg)
    p = MFluxImageProvider(tmp_path)
    assert (p._model, p._quantize, p._steps) == ("dev", 8, 20)


def test_exact_argv_and_deterministic_portable_sidecar(tmp_path, fake_bin, monkeypatch):
    binary = fake_bin()
    p = provider(tmp_path, binary)
    real_run = subprocess.run
    calls = []

    def spy(argv, **kwargs):
        assert isinstance(argv, list)
        assert kwargs["shell"] is False
        calls.append(argv)
        return real_run(argv, **kwargs)

    monkeypatch.setattr("src.assets.mflux_provider.subprocess.run", spy)
    scene = _make_scene(
        visual_prompt="  İstanbul yağmuru; $(echo nope)  ", asset_source="mflux"
    )
    result = p.acquire(scene, seed=42, plan_id="plan-one")
    guarded_prompt = "İstanbul yağmuru; $(echo nope). " + DEFAULT_NO_TEXT_POSITIVE
    guarded_negative = ", ".join(DEFAULT_NO_TEXT_NEGATIVE)
    assert calls[-1] == [
        str(binary),
        "--model",
        "schnell",
        "--prompt",
        guarded_prompt,
        "--negative-prompt",
        guarded_negative,
        "--quantize",
        "4",
        "--steps",
        "4",
        "--seed",
        "42",
        "--width",
        "1080",
        "--height",
        "1920",
        "--output",
        str(result.path),
    ]
    assert json.loads(binary.with_suffix(".argv").read_text()) == calls[-1][1:]
    assert result.path.parent == p.asset_root / "mflux"
    sidecar = Path(result.metadata["sidecar_path"])
    before = sidecar.read_bytes()
    assert json.loads(before) == dict(
        prompt=guarded_prompt,
        negative_prompt=guarded_negative,
        seed=42,
        model="schnell",
        quantize=4,
        steps=4,
        width=1080,
        height=1920,
        output_path=result.relative_path,
        plan_id="plan-one",
        scene_id=scene.scene_id,
    )
    assert "İstanbul" in sidecar.read_text(encoding="utf-8")
    assert p.acquire(scene, seed=42, plan_id="plan-one").path == result.path
    assert sidecar.read_bytes() == before
    for kwargs in (
        {"seed": 43, "plan_id": "plan-one"},
        {"seed": 42, "plan_id": "plan-two"},
    ):
        assert p.acquire(scene, **kwargs).path != result.path
    changed = scene.model_copy(update={"visual_prompt": "other"})
    assert p.acquire(changed, seed=42, plan_id="plan-one").path != result.path
    negative = scene.model_copy(update={"negative_prompt": "  bulanık  "})
    result = p.acquire(negative)
    assert calls[-1][5:7] == ["--negative-prompt", "bulanık, " + guarded_negative]
    assert (
        json.loads(Path(result.metadata["sidecar_path"]).read_text())["negative_prompt"]
        == "bulanık, " + guarded_negative
    )
    assert result.metadata["prompt"].endswith(DEFAULT_NO_TEXT_POSITIVE)


@pytest.mark.parametrize("quantize", [8, None, ""])
def test_overrides(tmp_path, fake_bin, quantize):
    weights = tmp_path / "weights"
    weights.mkdir()
    (weights / "model.safetensors").write_bytes(b"fixture")
    binary = fake_bin()
    p = provider(
        tmp_path,
        binary,
        model="dev",
        quantize=quantize,
        steps="20",
        width=90,
        height=160,
        output_subdir="custom",
        model_path=str(weights),
        forbid_text=False,
    )
    result = p.acquire(_make_scene(), output_dir=p.asset_root / "custom", seed=9)
    expected = ["--model", "dev", "--prompt", _make_scene().visual_prompt]
    if quantize == 8:
        expected += ["--quantize", "8"]
    expected += [
        "--path",
        str(weights),
        "--steps",
        "20",
        "--seed",
        "9",
        "--width",
        "90",
        "--height",
        "160",
        "--output",
        str(result.path),
    ]
    assert json.loads(binary.with_suffix(".argv").read_text()) == expected
    assert (result.width, result.height) == (90, 160)
    assert result.path.parent == p.asset_root / "custom"


@pytest.mark.parametrize("value", [None, ""])
def test_config_can_disable_quantization(tmp_path, value):
    p = MFluxImageProvider(
        tmp_path, config=Config({"assets": {"mflux": {"quantize": value}}})
    )
    assert p._quantize is None


def test_registry_plan_and_legacy_signatures(tmp_path, fake_bin):
    root = tmp_path / "assets"
    registry = create_default_registry(
        asset_root=root, config=Config({"tools": {"mflux_bin": str(fake_bin())}})
    )
    plan = _make_plan(root)
    for result in registry.acquire_for_plan(plan):
        data = json.loads(Path(result.metadata["sidecar_path"]).read_text())
        assert (data["plan_id"], data["seed"], data["width"], data["height"]) == (
            plan.plan_id,
            plan.seed,
            plan.width,
            plan.height,
        )
    # Existing providers without plan_id still work.
    assert len(registry.acquire_for_plan(plan, provider_override="fake")) == 2

    class Custom:
        name = "custom"

        def acquire(self, scene, **kwargs):
            return kwargs["plan_id"]

    assert (
        AssetProviderRegistry({"custom": Custom()}).acquire_for_scene(
            plan.scenes[0], provider_name="custom", plan_id=plan.plan_id
        )
        == plan.plan_id
    )


@pytest.mark.parametrize("configured", [False, True])
def test_missing_binary(tmp_path, monkeypatch, configured):
    monkeypatch.setattr("src.utils.executables.shutil.which", lambda name: None)
    cfg = Config(
        {"tools": {"mflux_bin": str(tmp_path / "absent") if configured else ""}}
    )
    with pytest.raises(ExecutableNotFoundError) as err:
        MFluxImageProvider(tmp_path, config=cfg).acquire(_make_scene())
    assert "tools.mflux_bin" in str(err.value) and "MFLUX_BIN" in str(err.value)


@pytest.mark.parametrize("kind", ["missing", "empty", "empty_file", "model"])
def test_missing_weights_preflight(tmp_path, fake_bin, kind):
    weights = tmp_path / "weights"
    if kind == "empty":
        weights.mkdir()
    if kind == "empty_file":
        weights.touch()
    binary = fake_bin()
    kwargs = {"model" if kind == "model" else "model_path": str(weights)}
    p = provider(tmp_path, binary, **kwargs)
    with pytest.raises(MFluxModelWeightsError) as err:
        p.acquire(_make_scene())
    assert "assets.mflux.model_path" in str(err.value) and "assets.mflux.model" in str(
        err.value
    )
    assert not binary.with_suffix(".argv").exists()


@pytest.mark.parametrize("cached", [False, True])
@pytest.mark.parametrize("inherited_offline", [None, "0"])
def test_cache_loading_is_offline(tmp_path, fake_bin, monkeypatch, cached, inherited_offline):
    cache = tmp_path / "isolated-cache"
    cache.mkdir()
    if cached:
        (cache / "model.safetensors").write_bytes(b"cached fixture")
    monkeypatch.setenv("HF_HUB_CACHE", str(cache))
    for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE"):
        if inherited_offline is None:
            monkeypatch.delenv(key, raising=False)
        else:
            monkeypatch.setenv(key, inherited_offline)
    binary = fake_bin("""
cache = Path(os.environ['HF_HUB_CACHE'])
if not (cache / 'model.safetensors').exists():
    # Model the loader's offline branch; never perform actual network I/O.
    if os.environ.get('HF_HUB_OFFLINE') != '1':
        (cache / 'download-attempted').touch()
        sys.exit(99)
    sys.stderr.write('LocalEntryNotFoundError: no cached weights available')
    sys.exit(7)
""")
    p = provider(tmp_path, binary)
    assert p._model_path is None
    if cached:
        assert p.acquire(_make_scene()).path.is_file()
    else:
        with pytest.raises(MFluxModelWeightsError) as err:
            p.acquire(_make_scene())
        for key in ("assets.mflux.model", "assets.mflux.model_path", "exit code 7"):
            assert key in str(err.value)
        assert not list(p.asset_root.rglob("*.png"))
        assert not list(p.asset_root.rglob("*.json"))
    assert not (cache / "download-attempted").exists()
    for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE"):
        assert os.environ.get(key) == inherited_offline


@pytest.mark.parametrize(
    "message, error",
    [
        (
            "LocalEntryNotFoundError: Cannot find the requested files in the local cache",
            MFluxModelWeightsError,
        ),
        ("No such file: model.safetensors", MFluxModelWeightsError),
        ("OfflineModeIsEnabled: HF_HUB_OFFLINE=1", MFluxModelWeightsError),
        ("Outgoing traffic has been disabled", MFluxModelWeightsError),
        ("metal allocation failed", MFluxExecutionError),
    ],
)
def test_failed_process(tmp_path, fake_bin, message, error):
    binary = fake_bin(
        f"out.write_bytes(b'partial')\nsys.stderr.write({message!r})\nsys.exit(7)\n",
        render=False,
    )
    p = provider(tmp_path, binary)
    with pytest.raises(error) as err:
        p.acquire(_make_scene())
    for text in [
        "exit code 7",
        "tools.mflux_bin",
        "assets.mflux.model",
        "assets.mflux.quantize",
        "assets.mflux.steps",
        message,
    ]:
        assert text in str(err.value)
    assert not list(p.asset_root.rglob("*.png"))


@pytest.mark.parametrize(
    "body, error, match, timeout_sec",
    [
        ("time.sleep(5)\n", MFluxExecutionError, "assets.mflux.timeout_sec", 0.5),
        ("", MFluxExecutionError, "exit code 0", 30),
        ("out.write_bytes(b'')\n", MFluxExecutionError, "non-empty", 30),
        ("out.write_bytes(b'corrupt')\n", AssetValidationError, "PNG", 30),
        (
            "out.write_bytes(b'\\x89PNG\\r\\n\\x1a\\n' + struct.pack('>I', 13) + b'IHDR' + struct.pack('>II', 1920, 1080))\n",
            AssetValidationError,
            "portrait",
            30,
        ),
    ],
)
def test_timeout_and_bad_outputs(tmp_path, fake_bin, body, error, match, timeout_sec):
    p = provider(tmp_path, fake_bin(body, render=False), timeout_sec=timeout_sec)
    with pytest.raises(error, match=match):
        p.acquire(_make_scene())
    assert not list(p.asset_root.rglob("*.json"))


@pytest.mark.parametrize(
    "key, value",
    [
        ("model", " "),
        ("model", None),
        ("quantize", True),
        ("quantize", 0),
        ("quantize", "1.5"),
        ("steps", False),
        ("steps", -1),
        ("width", 0),
        ("height", 1080),
        ("timeout_sec", float("nan")),
        ("timeout_sec", float("inf")),
        ("timeout_sec", 0),
        ("timeout_sec", True),
        ("output_subdir", "../escape"),
        ("output_subdir", ""),
        ("output_subdir", "."),
    ],
)
def test_invalid_config(tmp_path, key, value):
    with pytest.raises(AssetValidationError, match="assets.mflux." + key):
        MFluxImageProvider(tmp_path, config=Config({}), **{key: value})


@pytest.mark.parametrize(
    "kwargs",
    [{"seed": -1}, {"seed": True}, {"width": False}, {"height": 2}, {"plan_id": 9}],
)
def test_invalid_acquire_inputs(tmp_path, kwargs):
    with pytest.raises(AssetValidationError):
        MFluxImageProvider(tmp_path, config=Config({})).acquire(_make_scene(), **kwargs)


def test_paths_and_sanitized_ids(tmp_path, fake_bin):
    p = provider(tmp_path, fake_bin())
    with pytest.raises(AssetValidationError, match="paths.asset_root"):
        p.acquire(_make_scene(), output_dir=tmp_path / "outside")
    with pytest.raises(AssetValidationError, match="output_subdir"):
        provider(tmp_path, fake_bin(), output_subdir=str(tmp_path / "outside"))
    p.asset_root.mkdir()
    (p.asset_root / "link").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(AssetValidationError):
        p.acquire(_make_scene(), output_dir=p.asset_root / "link")
    scene = _make_scene(scene_id="../../evil")
    result = p.acquire(scene, plan_id="../../plan")
    assert result.path.parent == p.asset_root / "mflux"
    assert ".." not in result.path.name
    with pytest.raises(AssetValidationError, match="visual_prompt"):
        p.acquire(scene.model_copy(update={"visual_prompt": " "}))


def test_oserror_and_preserve_existing_output(tmp_path, fake_bin, monkeypatch):
    binary = fake_bin()
    p = provider(tmp_path, binary)
    scene = _make_scene()
    existing = p.acquire(scene)
    before = existing.path.read_bytes()
    sidecar = Path(existing.metadata["sidecar_path"])
    sidecar_before = sidecar.read_bytes()

    def fail(*args, **kwargs):
        raise OSError("cannot execute")

    monkeypatch.setattr("src.assets.mflux_provider.subprocess.run", fail)
    with pytest.raises(MFluxExecutionError, match="tools.mflux_bin"):
        p.acquire(scene, regenerate=True)
    assert existing.path.read_bytes() == before
    assert sidecar.read_bytes() == sidecar_before
    assert not list(existing.path.parent.glob("*.bak"))


def test_atomic_sidecar_failure_removes_temporary_file(tmp_path, fake_bin, monkeypatch):
    p = provider(tmp_path, fake_bin())

    def fail(*args):
        raise OSError("replace failed")

    monkeypatch.setattr("src.assets.mflux_provider.os.replace", fail)
    with pytest.raises(OSError, match="replace failed"):
        p.acquire(_make_scene())
    assert not list(p.asset_root.rglob("*.tmp"))
    assert not list(p.asset_root.rglob("*.json"))


def test_output_dir_can_be_asset_root(tmp_path, fake_bin):
    p = provider(tmp_path, fake_bin())
    result = p.acquire(_make_scene(), output_dir=p.asset_root)
    assert result.path.parent == p.asset_root


@pytest.mark.parametrize("key", ["width", "height"])
def test_acquire_rejects_string_dimensions(tmp_path, key):
    with pytest.raises(AssetValidationError, match=key):
        MFluxImageProvider(tmp_path, config=Config({})).acquire(
            _make_scene(), **{key: "1920"}
        )


@pytest.mark.parametrize("sidecar", [False, True])
def test_rejects_existing_output_symlink_escape(tmp_path, fake_bin, sidecar):
    p = provider(tmp_path, fake_bin())
    result = p.acquire(_make_scene())
    victim = result.path.with_suffix(".json") if sidecar else result.path
    victim.unlink()
    external = tmp_path / "outside"
    external.write_bytes(b"untouched")
    victim.symlink_to(external)
    with pytest.raises(AssetValidationError, match="paths.asset_root"):
        p.acquire(_make_scene())
    assert external.read_bytes() == b"untouched"


def test_rechecks_containment_after_subprocess(tmp_path, fake_bin):
    external = tmp_path / "outside.png"
    external.write_bytes(b"untouched")
    p = provider(
        tmp_path, fake_bin(f"out.symlink_to({str(external)!r})\n", render=False)
    )
    with pytest.raises(AssetValidationError, match="paths.asset_root"):
        p.acquire(_make_scene())
    assert external.read_bytes() == b"untouched"
    assert not list(p.asset_root.rglob("*.json"))


def _call_count(binary: Path) -> int:
    calls_file = binary.with_suffix(".calls")
    if not calls_file.exists():
        return 0
    return len(calls_file.read_text(encoding="utf-8").splitlines())


def test_reuse_skips_subprocess_and_executable_lookup(tmp_path, fake_bin):
    binary = fake_bin("Path(__file__).with_suffix('.calls').open('a').write('x\\n')\n")
    p = provider(tmp_path, binary, width=90, height=160)
    scene = _make_scene(
        visual_prompt="neon rooftop rain, vertical 9:16",
        asset_source="mflux",
    )

    first = p.acquire(scene, seed=42, plan_id="plan-reuse")
    assert _call_count(binary) == 1
    assert first.metadata["reused"] is False
    sidecar = Path(first.metadata["sidecar_path"])
    sidecar_before = sidecar.read_bytes()

    second = p.acquire(scene, seed=42, plan_id="plan-reuse")
    assert _call_count(binary) == 1
    assert second.path == first.path
    assert second.relative_path == first.relative_path
    assert (second.width, second.height) == (first.width, first.height)
    assert second.metadata["reused"] is True
    assert sidecar.read_bytes() == sidecar_before

    # Reuse must succeed even when tools.mflux_bin points to a missing binary.
    p_missing_bin = provider(
        tmp_path, tmp_path / "missing-mflux", width=90, height=160
    )
    third = p_missing_bin.acquire(scene, seed=42, plan_id="plan-reuse")
    assert _call_count(binary) == 1
    assert third.path == first.path
    assert third.relative_path == first.relative_path
    assert (third.width, third.height) == (first.width, first.height)
    assert third.metadata["reused"] is True


def test_input_changes_regenerate_at_new_paths(tmp_path, fake_bin):
    binary = fake_bin("Path(__file__).with_suffix('.calls').open('a').write('x\\n')\n")
    base_provider = provider(tmp_path, binary, width=90, height=160)
    scene = _make_scene(
        visual_prompt="rainy alley",
        asset_source="mflux",
    )

    results = [
        base_provider.acquire(scene, seed=10, width=90, height=160, plan_id="p1"),
        base_provider.acquire(
            scene.model_copy(update={"visual_prompt": "sunny rooftop"}),
            seed=10,
            width=90,
            height=160,
            plan_id="p1",
        ),
        base_provider.acquire(
            scene.model_copy(update={"negative_prompt": "blurry"}),
            seed=10,
            width=90,
            height=160,
            plan_id="p1",
        ),
        base_provider.acquire(scene, seed=11, width=90, height=160, plan_id="p1"),
        base_provider.acquire(scene, seed=10, width=96, height=160, plan_id="p1"),
        base_provider.acquire(scene, seed=10, width=90, height=180, plan_id="p1"),
        provider(tmp_path, binary, width=90, height=160, steps=8).acquire(
            scene, seed=10, width=90, height=160, plan_id="p1"
        ),
        provider(tmp_path, binary, width=90, height=160, model="dev").acquire(
            scene, seed=10, width=90, height=160, plan_id="p1"
        ),
        provider(tmp_path, binary, width=90, height=160, quantize=8).acquire(
            scene, seed=10, width=90, height=160, plan_id="p1"
        ),
    ]

    assert _call_count(binary) == len(results)
    assert all(res.metadata["reused"] is False for res in results)
    assert len({res.path for res in results}) == len(results)


@pytest.mark.parametrize(
    "corruption",
    [
        "corrupt_png",
        "empty_png",
        "non_portrait_png",
        "missing_sidecar",
        "corrupt_sidecar",
        "mismatched_prompt",
        "mismatched_width",
        "mismatched_output_path",
    ],
)
def test_invalid_cache_regenerates_in_place(tmp_path, fake_bin, corruption):
    binary = fake_bin(
        "Path(__file__).with_suffix('.calls').open('a').write('x\\n')\n"
        "if out.exists():\n"
        "    out = out.with_name(out.stem + '_1' + out.suffix)\n"
    )
    p = provider(tmp_path, binary, width=90, height=160)
    scene = _make_scene(asset_source="mflux")

    first = p.acquire(scene, seed=7, plan_id="plan-invalid")
    assert _call_count(binary) == 1
    sidecar = Path(first.metadata["sidecar_path"])

    if corruption == "corrupt_png":
        first.path.write_bytes(b"not a png")
    elif corruption == "empty_png":
        first.path.write_bytes(b"")
    elif corruption == "non_portrait_png":
        _write_png(first.path, 160, 90)
    elif corruption == "missing_sidecar":
        sidecar.unlink()
    elif corruption == "corrupt_sidecar":
        sidecar.write_text("{not valid json", encoding="utf-8")
    elif corruption == "mismatched_prompt":
        payload = json.loads(sidecar.read_text(encoding="utf-8"))
        payload["prompt"] = "different prompt"
        sidecar.write_text(json.dumps(payload), encoding="utf-8")
    elif corruption == "mismatched_width":
        payload = json.loads(sidecar.read_text(encoding="utf-8"))
        payload["width"] = first.width + 8
        sidecar.write_text(json.dumps(payload), encoding="utf-8")
    elif corruption == "mismatched_output_path":
        payload = json.loads(sidecar.read_text(encoding="utf-8"))
        payload["output_path"] = "mflux/other.png"
        sidecar.write_text(json.dumps(payload), encoding="utf-8")

    second = p.acquire(scene, seed=7, plan_id="plan-invalid")
    assert _call_count(binary) == 2
    assert second.path == first.path
    assert second.metadata["reused"] is False
    assert (second.width, second.height) == (90, 160)
    assert {entry.name for entry in first.path.parent.iterdir()} == {
        first.path.name,
        sidecar.name,
    }

    third = p.acquire(scene, seed=7, plan_id="plan-invalid")
    assert _call_count(binary) == 2
    assert third.path == first.path
    assert third.metadata["reused"] is True


def test_regenerate_true_overwrites_canonical_path_without_suffix(tmp_path, fake_bin):
    # Simulate real mflux-generate behaviour: if --output already exists, write *_1.png.
    # Also vary pixel bytes per invocation so we prove the canonical file was regenerated.
    binary = fake_bin(
        """calls_file = Path(__file__).with_suffix('.calls')
calls_file.open('a').write('x\\n')
n = len(calls_file.read_text().splitlines())
if out.exists():
    out = out.with_name(out.stem + '_1' + out.suffix)
w, h = int(arg('--width')), int(arg('--height'))
def chunk(kind, data):
    return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
pixel = bytes([n & 0xFF, 0, 0])
out.write_bytes(
    b'\\x89PNG\\r\\n\\x1a\\n'
    + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
    + chunk(b'IDAT', zlib.compress((b'\\x00' + pixel * w) * h))
    + chunk(b'IEND', b'')
)
""",
        render=False,
    )
    p = provider(tmp_path, binary, width=90, height=160)
    scene = _make_scene(asset_source="mflux")

    first = p.acquire(scene, seed=5, plan_id="plan-regen")
    assert _call_count(binary) == 1
    assert first.metadata["reused"] is False
    first_bytes = first.path.read_bytes()
    sidecar = Path(first.metadata["sidecar_path"])

    second = p.acquire(scene, seed=5, plan_id="plan-regen", regenerate=True)
    assert _call_count(binary) == 2
    assert second.path == first.path
    assert second.metadata["reused"] is False
    assert second.path.read_bytes() != first_bytes
    assert {entry.name for entry in first.path.parent.iterdir()} == {
        first.path.name,
        sidecar.name,
    }


def test_regenerate_failure_preserves_existing_png_and_sidecar(tmp_path, fake_bin):
    binary = fake_bin(
        """fail_flag = Path(__file__).with_suffix('.fail')
if fail_flag.exists():
    out.write_bytes(b'partial-corrupt')
    sys.stderr.write('simulated mflux crash')
    sys.exit(1)
"""
    )
    p = provider(tmp_path, binary, width=90, height=160)
    scene = _make_scene(asset_source="mflux")

    first = p.acquire(scene, seed=3, plan_id="plan-keep")
    sidecar = Path(first.metadata["sidecar_path"])
    png_before = first.path.read_bytes()
    sidecar_before = sidecar.read_bytes()

    binary.with_suffix(".fail").touch()
    with pytest.raises(MFluxExecutionError, match="exit code 1"):
        p.acquire(scene, seed=3, plan_id="plan-keep", regenerate=True)

    assert first.path.read_bytes() == png_before
    assert sidecar.read_bytes() == sidecar_before
    assert {entry.name for entry in first.path.parent.iterdir()} == {
        first.path.name,
        sidecar.name,
    }


@pytest.mark.parametrize("bad_value", [1, 0, "true", None])
def test_invalid_regenerate_type_raises_validation_error(tmp_path, bad_value):
    with pytest.raises(AssetValidationError, match="regenerate"):
        MFluxImageProvider(tmp_path, config=Config({})).acquire(
            _make_scene(), regenerate=bad_value
        )


def test_registry_regenerate_forwarding(tmp_path, fake_bin):
    root = tmp_path / "assets"
    binary = fake_bin("Path(__file__).with_suffix('.calls').open('a').write('x\\n')\n")
    registry = create_default_registry(
        asset_root=root, config=Config({"tools": {"mflux_bin": str(binary)}})
    )
    plan = _make_plan(root)

    # First plan acquisition runs mflux once per scene; second reuses both.
    first_assets = registry.acquire_for_plan(plan)
    assert _call_count(binary) == 2
    assert all(asset.metadata["reused"] is False for asset in first_assets)

    second_assets = registry.acquire_for_plan(plan)
    assert _call_count(binary) == 2
    assert all(asset.metadata["reused"] is True for asset in second_assets)

    # regenerate=True forwards through to mflux.
    regen_assets = registry.acquire_for_plan(plan, regenerate=True)
    assert _call_count(binary) == 4
    assert all(asset.metadata["reused"] is False for asset in regen_assets)

    # Providers without regenerate kwarg (fake and local) continue to work.
    assert len(registry.acquire_for_plan(plan, provider_override="fake", regenerate=True)) == 2

    local_img = _write_png(root / "images" / "still.png", 90, 160)
    local_plan_dict = plan.model_dump(mode="json")
    for scene_dict in local_plan_dict["scenes"]:
        scene_dict["asset_source"] = "local"
        scene_dict["asset_path"] = local_img.relative_to(root).as_posix()
    local_plan = type(plan).validate_with_asset_root(local_plan_dict, root)
    assert len(registry.acquire_for_plan(local_plan, provider_override="local", regenerate=True)) == 2

    # Custom **kwargs provider receives regenerate=True only when requested.
    seen_kwargs: list[dict[str, object]] = []

    class Custom:
        name = "custom"

        def acquire(self, scene, **kwargs):
            seen_kwargs.append(dict(kwargs))
            return kwargs

    custom_registry = AssetProviderRegistry({"custom": Custom()})
    custom_registry.acquire_for_scene(
        plan.scenes[0], provider_name="custom", plan_id=plan.plan_id
    )
    assert "regenerate" not in seen_kwargs[-1]
    assert seen_kwargs[-1]["plan_id"] == plan.plan_id

    custom_registry.acquire_for_scene(
        plan.scenes[0], provider_name="custom", plan_id=plan.plan_id, regenerate=True
    )
    assert seen_kwargs[-1]["regenerate"] is True


# ---------------------------------------------------------------------------
# BOT-036: configurable no-text guard
# ---------------------------------------------------------------------------


def _scene(*, visual_prompt, negative_prompt):
    return _make_scene(visual_prompt=visual_prompt, asset_source="mflux").model_copy(
        update={"negative_prompt": negative_prompt}
    )


def test_no_text_guard_on_by_default_in_argv_and_sidecar(tmp_path, fake_bin):
    binary = fake_bin()
    p = provider(tmp_path, binary)
    scene = _scene(visual_prompt="A man holds a lantern", negative_prompt="blurry, text")
    result = p.acquire(scene, seed=1, plan_id="plan-guard")
    argv = json.loads(binary.with_suffix(".argv").read_text())
    prompt = argv[argv.index("--prompt") + 1]
    negative = argv[argv.index("--negative-prompt") + 1]
    assert prompt == "A man holds a lantern. " + DEFAULT_NO_TEXT_POSITIVE
    terms = [term.strip() for term in negative.split(",")]
    assert terms[:2] == ["blurry", "text"]
    assert terms.count("text") == 1
    assert set(DEFAULT_NO_TEXT_NEGATIVE) <= set(terms)
    sidecar = json.loads(Path(result.metadata["sidecar_path"]).read_text())
    assert (sidecar["prompt"], sidecar["negative_prompt"]) == (prompt, negative)
    assert (result.metadata["prompt"], result.metadata["negative_prompt"]) == (prompt, negative)


@pytest.mark.parametrize("value", [False, "false", "0", "no"])
def test_forbid_text_false_leaves_prompts_unchanged(tmp_path, fake_bin, value):
    binary = fake_bin()
    p = MFluxImageProvider(
        tmp_path / "assets",
        config=Config(
            {"tools": {"mflux_bin": str(binary)}, "assets": {"mflux": {"forbid_text": value}}}
        ),
    )
    scene = _scene(visual_prompt="  A man holds a lantern  ", negative_prompt=" blurry ")
    assert p.build_prompts(scene) == ("A man holds a lantern", "blurry")
    p.acquire(scene, seed=1)
    argv = json.loads(binary.with_suffix(".argv").read_text())
    assert argv[argv.index("--prompt") + 1] == "A man holds a lantern"
    assert argv[argv.index("--negative-prompt") + 1] == "blurry"


@pytest.mark.parametrize(
    "negative", ["text, glyphs", ["text", " glyphs ", ""], ("text", "glyphs")]
)
def test_custom_no_text_clause_and_terms_from_config(tmp_path, negative):
    p = MFluxImageProvider(
        tmp_path,
        config=Config(
            {
                "assets": {
                    "mflux": {
                        "forbid_text": "true",
                        "no_text_positive": "Pure image, zero writing.",
                        "no_text_negative": negative,
                    }
                }
            }
        ),
    )
    scene = _scene(visual_prompt="A man on a pier.", negative_prompt="Text, blur")
    assert p.build_prompts(scene) == (
        "A man on a pier. Pure image, zero writing.",
        "Text, blur, glyphs",
    )


def test_no_text_guard_is_idempotent(tmp_path):
    p = MFluxImageProvider(tmp_path, config=Config({}))
    scene = _scene(visual_prompt="A man on a pier", negative_prompt="")
    prompt, negative = p.build_prompts(scene)
    again = p.build_prompts(
        scene.model_copy(update={"visual_prompt": prompt, "negative_prompt": negative})
    )
    assert again == (prompt, negative)
    assert prompt.count(DEFAULT_NO_TEXT_POSITIVE) == 1


@pytest.mark.parametrize(
    "key, value",
    [
        ("forbid_text", "maybe"),
        ("forbid_text", 2),
        ("forbid_text", None),
        ("no_text_positive", "  "),
        ("no_text_positive", 5),
        ("no_text_negative", " , "),
        ("no_text_negative", []),
        ("no_text_negative", ["text", 3]),
        ("no_text_negative", 7),
    ],
)
def test_invalid_no_text_config(tmp_path, key, value):
    with pytest.raises(AssetValidationError, match="assets.mflux." + key):
        MFluxImageProvider(tmp_path, config=Config({"assets": {"mflux": {key: value}}}))
    with pytest.raises(AssetValidationError, match="assets.mflux." + key):
        MFluxImageProvider(tmp_path, config=Config({}), **{key: value})
