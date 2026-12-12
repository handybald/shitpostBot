# Reviews — BOT-012

## review_rejected

<!-- RUN-0046 · acceptance · qa · 2026-12-04T00:03:54+00:00 -->

Both acceptance criteria are met, and almost every citation checks out against the code. I'm rejecting the change for one factual error. The new FFmpeg row says ffmpeg is called by bare name (Verified) and must be on PATH (Inferred). But the main render call, `VideoGenerator.generate()` (also used by `generate_from_combination`), hardcodes `/usr/bin/ffmpeg` at src/processors/video_generator.py:323. A statement labelled Verified is wrong, which breaks the task's scope rule that each statement be correctly marked Verified or Inferred.

### Corrective instructions

## What I checked
I read the actual working tree in the RUN-0046 worktree. `git diff --stat` shows only the two Knowledge files changed (+67/-2), and no Tasks/ or Decisions/ files. The DEC-033 and DEC-035 sections are unchanged: the diff touches only the opening sentence and the new sections above them.

I spot-checked these citations, and they are accurate:
- main.py:20-21 (load_dotenv), :32-41 (exit 1 if DB setup fails), :44-62 (run_bot), :82-89 (analytics), :103-167 (argparse and dispatch), :139-145 (exit 1 on config error)
- orchestrator.py:75-84 (service wiring) and :808-835 (S3 upload and presign)
- telegram_bot.py:16-17, :44-57 (admin `[0]` allows all users), :808
- instagram.py:43 (graph.instagram.com), :45-52 (from_config reads only user_id, access_token, api_version), :56-63 (ffprobe), :90-110 (boto3), and endpoints :137, :190, :227, :337
- llm_provider.py class lines 27/41/120/196/268/374, and getenv GEMINI_API_KEY at :457 and :495
- gemini_content_generator.py:51 and :93-103
- pexels_downloader.py:29 and :68; content_downloader.py:34-46 and :120
- quality_checker.py:63-68
- config_loader.py:15-78: it warns and does not raise, which matches the doc. BOT-006's "fail fast" is not what the code does, and the doc correctly does not repeat the plan's claim.
- src/database/__init__.py:8 (hardcoded URL), :11-23 (WAL and create_all)
- config.yaml:3-24 and :148-156
- requirements.txt:8 lists alembic, and the repo has no alembic.ini or migrations directory. google-genai is not in requirements.txt.
- grep finds no reads of database.url, storage.*, app_id/app_secret, ENVIRONMENT, or OPENAI_API_KEY/ANTHROPIC_API_KEY in src/ or main.py.
- .env.example has no PEXELS or PIXABAY keys.
- Only tests/test_config_loader.py exists.
- No secret values appear in either doc: names only.

pytest result: `16 passed in 0.03s` (I ran it with the shitpostBot .venv).

## Correction the Developer must make
In Integrations.md, FFmpeg row:
- Replace "called by bare name" with something like: "`generate()` invokes the absolute path `/usr/bin/ffmpeg` (`video_generator.py:323`). The other ffmpeg/ffprobe calls use bare names (`video_generator.py:356`, `:491`; `quality_checker.py:63`; `instagram.py:58`)."
- Change the PATH inference to say that `generate()` needs ffmpeg at `/usr/bin/ffmpeg` specifically. **Inferred**: that path normally does not exist on macOS, where Homebrew installs to /opt/homebrew/bin.
- Add `:323` to the Verified citations. Optionally record this in the Architecture.md VideoGenerator row as well.

Optional (does not block approval): `S3_BUCKET_NAME` is also missing from `.env.example`, just like PEXELS/PIXABAY. Note it the same way for consistency.

## Manual test steps
1. Open .projectos/management/Knowledge/Architecture.md. Expected: the "System map" section appears above "Verified facts: renderer direction…", and the DEC-033 text is the same as on main (`git diff main -- <file>` shows no `-` lines inside that section).
2. Open Integrations.md. Expected: the FFmpeg row mentions `/usr/bin/ffmpeg` at `video_generator.py:323`. Then run `grep -n '/usr/bin/ffmpeg' src/processors/video_generator.py` and confirm it prints line 323.
3. A human reviewer approves the wording (Definition of Done).

### Findings

- [medium] Integrations.md FFmpeg row says ffmpeg/ffprobe are 'called by bare name' (Verified) and must be on PATH (Inferred). Actually, VideoGenerator.generate(), the main render path that generate_from_combination calls at :423, hardcodes '/usr/bin/ffmpeg' at video_generator.py:323. Expected: the absolute path is documented. Actual: the statement is labelled Verified but is wrong, and it hides a portability problem on macOS. (`.projectos/management/Knowledge/Integrations.md`)
- [low] S3_BUCKET_NAME is listed as a required env var but is missing from .env.example (as are PEXELS_API_KEY and PIXABAY_API_KEY). The doc flags the missing Pexels/Pixabay keys but not this one. (`.projectos/management/Knowledge/Integrations.md`)
- [info] Code-level problems the docs correctly record (out of scope, do not fix here): Alembic is declared with no migrations; google-genai is missing from requirements.txt; OPENAI/ANTHROPIC keys are not wired (llm.api_key is bound to GEMINI_API_KEY); the DB URL is hardcoded while config database.url goes unused; BOT-006 'fail fast' actually only logs a warning; IG app_id/app_secret are unused.

### Acceptance criteria

- PASS: Architecture.md lists the entry point, main components and DB location, each with a file-path citation — Entry point: main.py with citations :20-21, :103-167, :44-62, :139-145, all confirmed by reading the code. The component table covers controllers, services, processors, analytics, utils and agents, with path:line citations (e.g. orchestrator.py:75-84 matches the wiring code). DB: sqlite:///./database/bot.db at src/database/__init__.py:8, confirmed.
- PASS: Integrations.md lists every external service with the env var names it needs (names only, no values) — Rows for Telegram, Instagram Graph, S3, Gemini, OpenAI, Anthropic, Pexels, Pixabay and FFmpeg, each with env var names only. The names match .env.example, config.yaml:3-24 and os.getenv calls (content_downloader.py:34,37; pexels_downloader.py:29; llm_provider.py:457). No values appear in the doc.
- FAIL: Scope: each statement marked Verified (with path) or Inferred, accurately — FFmpeg row: 'Verified: called by bare name' is false. video_generator.py:323 uses "/usr/bin/ffmpeg" in generate(). All other spot-checked Verified statements are accurate.
- PASS: Existing DEC-033/DEC-035 sections unchanged; only the two Knowledge files modified — git diff --stat shows only Architecture.md (+51/-1) and Integrations.md (+18/-2). The hunks touch only the intro line and the inserted sections.
- PASS: Out of scope respected (no code, Tasks/, or Decisions/ changes); tests still pass — git status shows only the 2 Knowledge files modified. pytest -q: 16 passed in 0.03s.

## review_approved

<!-- RUN-0046 · acceptance · qa · 2026-12-04T00:05:13+00:00 -->

I'm approving BOT-012. Both acceptance criteria are met, and the factual error that caused the last rejection is fixed. Integrations.md and Architecture.md now say that VideoGenerator.generate() hardcodes /usr/bin/ffmpeg (src/processors/video_generator.py:323) and that the other ffmpeg/ffprobe calls use bare names (video_generator.py:356, :491, :522; quality_checker.py:63; instagram.py:59). I checked those lines and they match. I spot-checked the other citations against the code and found no errors. Only the two Knowledge files changed, and the DEC-033 and DEC-035 sections are untouched.

### Findings

- [info] The code still has the defect the doc now describes: VideoGenerator.generate() hardcodes /usr/bin/ffmpeg at line 323, a path that normally doesn't exist on macOS/Homebrew. The doc records this correctly. Fixing the code is out of scope for this task. (`src/processors/video_generator.py`)
- [info] The plan said config_loader 'fails fast' after BOT-006, but the code only logs a warning and turns the value into None. The doc follows the code, which is correct. (`src/utils/config_loader.py`)
- [low] Discrepancies the doc records, carried over from the plan: alembic is declared but has no migrations, google-genai is missing from requirements.txt, OPENAI_API_KEY and ANTHROPIC_API_KEY are not wired, PEXELS_API_KEY and PIXABAY_API_KEY are missing from .env.example, and the DB URL is hardcoded while config database.url is unused. They should become follow-up tasks.

### Acceptance criteria

- PASS: Architecture.md lists the entry point, main components and DB location, each with a file-path citation — The entry point main.py is cited at :20-21, :103-129, :139-145, and I checked those lines. The components table has a path:line for every row, and I spot-checked orchestrator.py:16/56/59/79-84/810, llm_provider.py class lines, video_generator.py:323, audio_processor.py:15-17 and content_selector.py:30. The DB is sqlite:///./database/bot.db, cited to src/database/__init__.py:8, which matches.
- PASS: Integrations.md lists every external service with the env var names it needs (names only, no values) — The table covers Telegram, Instagram Graph API, S3, Gemini, OpenAI, Anthropic, Pexels, Pixabay and FFmpeg/ffprobe. The env var names match .env.example and the os.getenv calls in src/. The diff contains no values or placeholders (grep 'your_' finds 0 hits).
- PASS: Each statement is marked Verified (with path) or Inferred, and the labels are correct (scope rule; the previous rejection was on this point) — The FFmpeg row now matches the code: video_generator.py:323 is '/usr/bin/ffmpeg' and the bare names are at :356/:491/:522, quality_checker.py:63 and instagram.py:59. The launch scripts, boto3 credential chain, SDK env fallback and macOS path claims are labelled Inferred.
- PASS: Only the two Knowledge files changed, and the DEC-033/DEC-035 sections are kept unchanged — git diff --stat shows 2 files, Architecture.md and Integrations.md. Both diff hunks only replace the opening sentence and add sections above the 'Verified facts' headings.

## review_approved

<!-- RUN-0046 · evaluation · manager · 2026-12-04T00:05:38+00:00 -->

Approved. Project OS skipped deterministic verification because this is a documentation-only change and no verification commands are configured, so I judged the diff directly. Architecture.md now maps the entry point (main.py and its CLI modes), every src/ component and the DB location, with Verified/Inferred labels and path:line citations. Integrations.md lists every external service with env var names only. The earlier FFmpeg error is fixed: video_generator.py:323 does call "/usr/bin/ffmpeg". Every citation I spot-checked matched the code. Only the two Knowledge files changed, and the DEC-033 and DEC-035 sections are untouched.

### Findings

- [low] config_loader warns rather than raising on unset ${VAR} without default, despite BOT-006 being titled 'fail fast'. The documentation correctly reflects the code; flagging the behavioural gap for human review. (`src/utils/config_loader.py`)
- [low] VideoGenerator.generate() hardcodes /usr/bin/ffmpeg (documented); likely breaks on macOS/Homebrew. Out of scope here; candidate follow-up. (`src/processors/video_generator.py`)
- [info] Documented discrepancies (google-genai not in requirements, OPENAI/ANTHROPIC keys not wired, PEXELS/PIXABAY keys absent from .env.example, Alembic declared without migrations, DB URL hardcoded vs config database.url) are candidates for backlog tasks. (`.projectos/management/Knowledge/Integrations.md`)

### Acceptance criteria

- PASS: Architecture.md lists the entry point, main components and DB location, each with a file-path citation — The 'System map (verified against code, BOT-012)' section covers the entry point (main.py:20-21, :103-129, :148-167), a components table for controllers, services, processors, analytics, utils and agents with path:line citations, and the database (src/database/__init__.py:8, confirmed DATABASE_URL at line 8). Each statement carries a Verified or Inferred label.
- PASS: Integrations.md lists every external service with the env var names it needs (names only, no values) — The inventory table covers Telegram, Instagram Graph API, AWS S3, Gemini, OpenAI, Anthropic, Pexels, Pixabay and FFmpeg/ffprobe, plus a line on ENVIRONMENT. It gives env var names only, with no values or placeholders. I confirmed the 'not wired' claims with grep (no matches in src/ or main.py) and the FFmpeg claim at video_generator.py:323.
- PASS: Scope: only the two Knowledge files changed; DEC-033/DEC-035 sections preserved — The diff touches only Architecture.md and Integrations.md. Each hunk replaces only the opening sentence and adds a new section above the existing 'Verified facts' sections.
- PASS: Deterministic verification — Skipped by Project OS (documentation-only change, no commands configured). I judged the diff by direct inspection.
