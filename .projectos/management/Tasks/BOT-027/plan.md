# Plan — BOT-027

## Instructions for the developer (manager)

<!-- RUN-0088 · plan · manager · 2026-12-12T19:38:35+00:00 -->

## Acceptance criteria
- `src/services/content_downloader.py` and `src/services/pexels_downloader.py` do not exist.
- `git grep -n -i -E 'pexels|pixabay|yt.dlp|youtube_dl|reddit' -- src config .env.example setup_credentials.py validate_deployment.py README.md` prints nothing (exits non-zero with empty stdout).
- New unit test `tests/unit/test_no_stock_downloaders.py` passes and proves zero stock-downloader modules or references (`pexels`, `pixabay`, `reddit`, `yt_dlp`, `youtube_dl`, `content_downloader`, `pexels_downloader`) exist in or are reachable from `src/`.
- `python -m pytest -q tests` and `python -m compileall -q src` both exit 0 (using the project's Python >= 3.12 environment).

## Implementation steps

### 1. Delete legacy stock-footage downloader modules
Delete both files:
- `src/services/content_downloader.py`
- `src/services/pexels_downloader.py`

Before/after deleting, run a repository-wide search (`git grep -n -E 'content_downloader|pexels_downloader|ContentDownloader|PexelsDownloader|create_pexels_downloader'`) across `src/`, `tests/`, `scripts/`, and root `.py` files to confirm nothing imports or references them. (Inspection confirmed `src/services/__init__.py`, `src/controllers/orchestrator.py`, `main.py`, and `validate_deployment.py` do not import either module.)

### 2. Remove remaining stock API / downloader references in scope
Apply these minimal, surgical edits:
- `src/database/models.py`:
  - Line 20 (`Video.source`): change inline comment `# pexels, pixabay, local` to `# local` (or `# local, mflux`). Keep the `Video` table and `source = Column(String(50))` column definition completely unchanged for Alembic backward compatibility.
  - Line 43 (`Music.source`): optionally update inline comment `# freesound, local` to `# local` (schema unchanged).
- `README.md`:
  - Remove lines 104–105 from the Core Components table:
    - `| `src/services/content_downloader.py` | Content downloads |`
    - `| `src/services/pexels_downloader.py` | Pexels video downloads |`
  - Note: The `content_sources.py` reference originally noted at `README.md:129` was already removed in `BOT-009`. Do NOT overhaul other sections of `README.md` (out of scope).
- Verify `config/`, `.env.example`, `setup_credentials.py`, `validate_deployment.py`, and all remaining files under `src/` with:
  ```bash
  git grep -n -i -E 'pexels|pixabay|yt.dlp|youtube_dl|reddit' -- src config .env.example setup_credentials.py validate_deployment.py README.md
  ```
  (Inspection of `config/config.yaml`, `.env.example`, `setup_credentials.py`, `validate_deployment.py`, and all read `src/` modules found zero additional matches; if `git grep` reveals any uninspected file under `src/` or `config/`, remove the stock-downloader reference cleanly without breaking unrelated behavior.)

### 3. Add import-graph regression unit test (`tests/unit/test_no_stock_downloaders.py`)
Create `tests/unit/test_no_stock_downloaders.py` following existing unit-test conventions (`tests/unit/test_content_plan.py`, `pytest.ini` with `testpaths = tests` and `asyncio_mode = strict`, strictly offline / zero network calls per `tests/conftest.py`).

Implement reusable helper functions inside the test module and cover all of the following cases:
1. **Deleted modules absent and unimportable**:
   - Assert `(REPO_ROOT / "src" / "services" / "content_downloader.py")` and `(REPO_ROOT / "src" / "services" / "pexels_downloader.py")` do not exist.
   - Assert `importlib.util.find_spec("src.services.content_downloader") is None` and `importlib.util.find_spec("src.services.pexels_downloader") is None`.
   - Assert no `.py` file under `src/` has a filename/stem containing any forbidden token (`pexels`, `pixabay`, `reddit`, `yt_dlp`, `yt-dlp`, `youtube_dl`, `youtube-dl`, `content_downloader`, `pexels_downloader`).
2. **Static AST import-graph traversal across all `src/**/*.py`**:
   - Discover all `.py` files under `REPO_ROOT / "src"` (assert the list is non-empty so path bugs cannot silently pass).
   - Parse every file with `ast.parse` and extract:
     - All `ast.Import` module names.
     - All `ast.ImportFrom` resolved module paths (resolving relative imports using the file's dotted module path under `src`) and imported symbol names.
     - Dynamic imports via `importlib.import_module(...)` and `__import__(...)` when called with string literal arguments.
   - Build the directed dependency graph across all discovered `src.*` modules (and `main.py` if present) and traverse the full transitive import closure from every `src.*` module, asserting zero direct or transitive edges reference any forbidden token (`pexels`, `pixabay`, `reddit`, `yt_dlp`, `youtube_dl`, `content_downloader`, `pexels_downloader`).
   - Fail with an actionable report naming each offending `file:line` and import target.
3. **Source-text reference scan across all `src/**/*.py`**:
   - Scan every `.py` file under `src/` with a case-insensitive regex matching `pexels|pixabay|yt[._-]?dlp|youtube[._-]?dl|reddit|content_downloader|pexels_downloader`.
   - Assert zero matches (catches string URLs, env var names like `PEXELS_API_KEY`, subprocess invocations like `[sys.executable, "-m", "yt_dlp"]`, and comments).
4. **Runtime `sys.modules` reachability check**:
   - Import the core production packages/modules (`src.controllers.orchestrator`, `src.services`, `src.services.gemini_content_generator`, `src.assets`, `src.rendering`, `src.content_plan`, `src.database`, `src.processors`) and assert no module name in `sys.modules` contains any forbidden token.
5. **Negative self-tests (using `tmp_path`)**:
   - Verify the AST import scanner and source reference scanner actually flag synthetic Python files containing:
     - `import yt_dlp` / `from youtube_dl import YoutubeDL`
     - `from src.services.pexels_downloader import PexelsDownloader`
     - `importlib.import_module("pixabay")`
     - `subprocess.run([sys.executable, "-m", "yt_dlp", url])`
     - `os.getenv("PEXELS_API_KEY")` and `"https://www.reddit.com/r/..."`

### 4. Minimal durable Knowledge updates
Keep edits strictly minimal and in place (do NOT rewrite the full documents; do NOT touch `.projectos/management/Tasks/`, `Decisions/`, or `Reports/`):
- `.projectos/management/Knowledge/Architecture.md`:
  - Remove the `src/services/pexels_downloader.py, src/services/content_downloader.py` row from the Components table (line 34).
  - Update the "Note on legacy stock-media code" paragraph (lines 60–62) to record that both modules were deleted in `BOT-027` and guarded by `tests/unit/test_no_stock_downloaders.py`.
- `.projectos/management/Knowledge/Integrations.md`:
  - Remove the `Pexels` and `Pixabay` rows (lines 21–22) from the current-code External services inventory table (keep the `Verified facts: excluded media and TTS integrations` section referencing DEC-033).

### 5. Verification
Run and report verbatim evidence for every acceptance criterion in your structured `verification` field:
1. Confirm `src/services/content_downloader.py` and `src/services/pexels_downloader.py` are absent (`test ! -e ...`).
2. Run:
   ```bash
   git grep -n -i -E 'pexels|pixabay|yt.dlp|youtube_dl|reddit' -- src config .env.example setup_credentials.py validate_deployment.py README.md
   ```
   Confirm it prints nothing.
3. Run:
   ```bash
   python -m pytest -q tests
   python -m compileall -q src
   ```
   (Use `.venv/bin/python` or `venv/bin/python` if that is the project's Python >= 3.12 venv.) Confirm both exit 0 and `tests/unit/test_no_stock_downloaders.py` passes.

## Constraints
- Do not commit, push, merge, or modify credentials.
- Do not create or edit files under `.projectos/management/Tasks/`, `.projectos/management/Decisions/`, or `.projectos/management/Reports/`.
- Do not add new dependencies to `requirements.txt` (test must use Python standard library + existing `pytest`).
