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
from src.utils.config_loader import CONFIG_PATH, Config, load_config
from src.utils.executables import ExecutableNotFoundError
from tests.unit.test_asset_providers import _make_plan, _make_scene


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
    )
    assert data["assets"]["mflux"] == expected
    assert not caplog.records
    p = MFluxImageProvider(tmp_path, config=Config({}))
    assert isinstance(p, AssetProvider) and p.name == "mflux"
    for key, value in expected.items():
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
    assert calls[-1] == [
        str(binary),
        "--model",
        "schnell",
        "--prompt",
        scene.visual_prompt.strip(),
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
        prompt=scene.visual_prompt.strip(),
        negative_prompt="",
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
    assert calls[-1][5:7] == ["--negative-prompt", "bulanık"]
    assert (
        json.loads(Path(result.metadata["sidecar_path"]).read_text())["negative_prompt"]
        == "bulanık"
    )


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

    def fail(*args, **kwargs):
        raise OSError("cannot execute")

    monkeypatch.setattr("src.assets.mflux_provider.subprocess.run", fail)
    with pytest.raises(MFluxExecutionError, match="tools.mflux_bin"):
        p.acquire(scene)
    assert existing.path.read_bytes() == before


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
