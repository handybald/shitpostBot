"""DEC-033: production code must not source stock footage (BOT-027)."""

from __future__ import annotations

import ast
import importlib
import importlib.util
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
FORBIDDEN = re.compile(
    r"pexels|pixabay|yt[._-]?dlp|youtube[._-]?dl|reddit|content_downloader|pexels_downloader",
    re.IGNORECASE,
)


def production_files(root: Path) -> list[Path]:
    files = sorted((root / "src").rglob("*.py"))
    assert files, f"No Python source files found in {root / 'src'}"
    return files


def module_name(path: Path, root: Path) -> str:
    parts = path.relative_to(root).with_suffix("").parts
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def import_targets(path: Path, root: Path) -> list[tuple[int, str]]:
    """Resolve static and literal dynamic imports without executing source."""
    module = module_name(path, root)
    package = module if path.stem == "__init__" else module.rpartition(".")[0]
    targets = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path))):
        if isinstance(node, ast.Import):
            targets.extend((node.lineno, alias.name) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            name = "." * node.level + (node.module or "")
            target = importlib.util.resolve_name(name, package) if node.level else name
            targets.append((node.lineno, target))
            targets.extend((node.lineno, f"{target}.{alias.name}") for alias in node.names)
        elif isinstance(node, ast.Call) and node.args:
            func = node.func
            dynamic = (
                isinstance(func, ast.Name) and func.id == "__import__"
            ) or (
                isinstance(func, ast.Attribute)
                and isinstance(func.value, ast.Name)
                and func.value.id == "importlib"
                and func.attr == "import_module"
            )
            arg = node.args[0]
            if dynamic and isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                target = arg.value
                if target.startswith("."):
                    target = importlib.util.resolve_name(target, package)
                targets.append((node.lineno, target))
    return targets


def graph_violations(root: Path, roots: list[str] | None = None) -> list[str]:
    files = production_files(root)
    if (root / "main.py").is_file():
        files.append(root / "main.py")
    paths = {module_name(path, root): path for path in files}
    graph = {name: import_targets(path, root) for name, path in paths.items()}
    pending = list(roots) if roots is not None else list(graph)
    visited = set()
    violations = set()
    while pending:
        name = pending.pop()
        if name in visited or name not in graph:
            continue
        visited.add(name)
        for line, target in graph[name]:
            if FORBIDDEN.search(target):
                violations.add(f"{paths[name].relative_to(root)}:{line}: import {target}")
            # Importing a child executes its package initializers as well.
            parts = target.split(".")
            pending.extend(".".join(parts[:end]) for end in range(1, len(parts) + 1))
    return sorted(violations)


def source_violations(paths: list[Path]) -> list[str]:
    return [
        f"{path}:{line_number}: {match.group()}"
        for path in paths
        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        for match in FORBIDDEN.finditer(line)
    ]


def test_legacy_modules_absent_and_unimportable() -> None:
    for name in ("content_downloader", "pexels_downloader"):
        assert not (REPO_ROOT / "src" / "services" / f"{name}.py").exists()
        assert importlib.util.find_spec(f"src.services.{name}") is None
    offenders = [
        str(path.relative_to(REPO_ROOT))
        for path in production_files(REPO_ROOT)
        if FORBIDDEN.search(str(path.relative_to(REPO_ROOT)))
    ]
    assert not offenders, "Forbidden module paths:\n" + "\n".join(offenders)


def test_production_import_graph_has_no_stock_downloaders() -> None:
    violations = graph_violations(REPO_ROOT)
    assert not violations, "Forbidden imports:\n" + "\n".join(violations)


def test_production_source_has_no_stock_references() -> None:
    violations = source_violations(production_files(REPO_ROOT))
    assert not violations, "Forbidden source references:\n" + "\n".join(violations)


def test_core_runtime_imports_load_no_stock_modules() -> None:
    for name in (
        "src.controllers.orchestrator", "src.services",
        "src.services.gemini_content_generator", "src.assets", "src.rendering",
        "src.content_plan", "src.database", "src.processors",
    ):
        importlib.import_module(name)
    offenders = [name for name in sys.modules if FORBIDDEN.search(name)]
    assert not offenders, f"Forbidden loaded modules: {sorted(offenders)}"


@pytest.mark.parametrize(
    ("source", "target"),
    [
        ("import yt_dlp", "yt_dlp"),
        ("from youtube_dl import YoutubeDL", "youtube_dl.YoutubeDL"),
        ("from src.services.pexels_downloader import PexelsDownloader",
         "src.services.pexels_downloader.PexelsDownloader"),
        ('importlib.import_module("pixabay")', "pixabay"),
        ('__import__("reddit")', "reddit"),
        ("from . import pexels_downloader", "src.pexels_downloader"),
    ],
)
def test_scanners_reject_forbidden_imports(tmp_path: Path, source: str, target: str) -> None:
    path = tmp_path / "src" / "example.py"
    path.parent.mkdir()
    path.write_text(source, encoding="utf-8")
    assert (1, target) in import_targets(path, tmp_path)
    assert f"src/example.py:1: import {target}" in graph_violations(tmp_path)
    assert source_violations([path])


@pytest.mark.parametrize("source", [
    'subprocess.run([sys.executable, "-m", "yt_dlp", url])',
    'os.getenv("PEXELS_API_KEY")',
    'url = "https://www.reddit.com/r/example"',
    '# install yt-dlp or youtube-dl',
])
def test_source_scanner_rejects_non_import_references(tmp_path: Path, source: str) -> None:
    path = tmp_path / "example.py"
    path.write_text(source, encoding="utf-8")
    assert source_violations([path])
    assert not import_targets(path, tmp_path)


def test_graph_follows_transitive_relative_imports_and_cycles(tmp_path: Path) -> None:
    package = tmp_path / "src" / "nested"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("from . import bridge\n", encoding="utf-8")
    (package / "bridge.py").write_text("from .. import leaf\n", encoding="utf-8")
    (tmp_path / "src" / "leaf.py").write_text(
        'import src.nested\n__import__("pixabay")\n', encoding="utf-8"
    )
    assert graph_violations(tmp_path, roots=["src.nested"]) == [
        "src/leaf.py:2: import pixabay"
    ]
