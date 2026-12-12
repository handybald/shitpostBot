# Plan — BOT-025

## Instructions for the developer (manager)

<!-- RUN-0072 · plan · manager · 2026-12-06T00:31:53+00:00 -->

## Acceptance criteria

- [ ] `git grep -n 'video_search_terms' -- src/services/gemini_content_generator.py` prints nothing (exit status 1 / empty stdout).
- [ ] Unit tests with a mocked Gemini client pass for valid `tr` (including Turkish Unicode characters `ğüşiöçİĞÜŞÖÇ`) and `en` `ContentPlan` responses.
- [ ] Unit tests verify that invalid LLM output (malformed JSON, schema/timeline violations, forbidden extra fields such as `video_search_terms`, wrong language, empty responses, or API errors) is retried up to `max_retries` (default `3`) and then raises `ContentPlanGenerationError` with no silent stock fallback.
- [ ] `tests/conftest.py` `no_real_network` blocks outbound `urllib` (`urllib.request` / `http.client`) and `httpx` (sync and async) calls in addition to `requests` (including `requests.Session`).
- [ ] `python -m pytest -q tests/unit/test_gemini_content_plan.py` exits `0`.
- [ ] Full existing test suite `python -m pytest -q` exits `0` (no regressions from `conftest.py` hardening or `GeminiContentGenerator` refactor).

## Scope & Files to Change

Modify only these files (do **not** modify `requirements.txt`, `src/services/llm_provider.py`, `src/controllers/orchestrator.py`, or `src/services/content_downloader.py` — `BOT-007` is already landed, and orchestrator/stock-downloader changes belong to `BOT-026` and `BOT-027`):

1. **Modify** `src/services/gemini_content_generator.py`
2. **Modify** `tests/conftest.py`
3. **Create** `tests/unit/test_gemini_content_plan.py`

## Detailed Implementation Instructions

### 1. Refactor `src/services/gemini_content_generator.py`

Import the typed contract from `src.content_plan.models` (implemented in `BOT-019`):
- `AssetSource`, `ColorGrade`, `ContentPlan`, `FRAME_RATE`, `Language`, `MAX_DURATION_SEC`, `MAX_SCENES`, `MIN_DURATION_SEC`, `MIN_SCENES`, `MotionPreset`, `Scene`, `Transition`, `VIDEO_HEIGHT`, `VIDEO_WIDTH`.
- Use `typing.get_args(...)` on `Language`, `AssetSource`, `MotionPreset`, `Transition`, and `ColorGrade` so allowed enum lists in the prompt and argument checks stay in sync with `src/content_plan/models.py`.

#### Remove legacy stock/animal code and fallbacks completely
Delete all of the following from `src/services/gemini_content_generator.py`:
- `ContentSuggestion` dataclass (contained `video_search_terms` and `music_search_terms`).
- Forced animal/predator/fight prompt instructions (previously at line 358) and `VIDEO_STYLES` / `PHONK_VIBES` / `suggest_video_style` / `suggest_phonk_music_vibe`.
- All silent fallback generators and hardcoded stock search dictionaries: `_fallback_content_idea`, `_fallback_redpill_prompt`, `_fallback_two_part_quote`, `music_searches`, `video_searches` (previously at lines 468-724).
- Legacy methods `generate_content_idea`, `generate_redpill_prompt`, `generate_two_part_quote`, `_build_generation_prompt`, `_parse_gemini_response`, and `_sanitize_caption` (which injected hardcoded English `#Motivation #Mindset #Success` hashtags).
- Verify zero occurrences of `video_search_terms` remain anywhere in `src/services/gemini_content_generator.py` (including comments and docstrings).

#### Add `ContentPlanGenerationError`
```python
class ContentPlanGenerationError(Exception):
    """Raised when GeminiContentGenerator cannot produce a valid ContentPlan."""

    def __init__(
        self,
        message: str,
        *,
        attempts: int = 0,
        errors: Optional[list[str]] = None,
        last_error: Optional[Exception] = None,
    ) -> None:
        super().__init__(message)
        self.attempts = attempts
        self.errors = list(errors) if errors else []
        self.last_error = last_error
```

#### Constructor & backwards-compatible initialization
Keep `GeminiContentGenerator` and `create_gemini_generator` constructible with zero arguments so `src/controllers/orchestrator.py:86` (`GeminiContentGenerator()`) continues to import and initialize cleanly until `BOT-026` rewires it:
```python
class GeminiContentGenerator:
    DEFAULT_MODEL = "gemini-2.5-flash"
    DEFAULT_MAX_RETRIES = 3

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        model_name: Optional[str] = None,
        client: Any = None,
        max_retries: int = DEFAULT_MAX_RETRIES,
        asset_root: Optional[Path | str] = None,
    ) -> None:
```
- Validate `max_retries`: reject `bool`, non-`int`, or `< 1` with `ValueError`.
- Store `self.model_name = model_name or self.DEFAULT_MODEL`, `self.max_retries = max_retries`, `self.asset_root = Path(asset_root) if asset_root is not None else None`.
- If `client is not None`: set `self.genai_client = client`, `self.client = client`, `self.api_key = api_key`. Do not import `google.genai` or read `GEMINI_API_KEY`.
- Otherwise:
  - `self.api_key = api_key or os.getenv("GEMINI_API_KEY")`.
  - If `not self.api_key or self.api_key == "your_gemini_api_key_here"`: log a warning (never log key values) and set `self.genai_client = None` and `self.client = None`.
  - Else: lazily `from google import genai`, initialize `self.genai_client = genai.Client(api_key=self.api_key)`, set `self.client = self.genai_client`. Catch `ImportError` and `Exception`, log error, and leave `self.genai_client = None` / `self.client = None`.

#### `generate_content_plan(...) -> ContentPlan`
Provide a clean, typed method:
```python
def generate_content_plan(
    self,
    theme: Optional[str] = None,
    language: Language = "en",
    *,
    style: str = "redpill_motivational",
    target_duration_sec: float = 12.0,
    scene_count: Optional[int] = None,
    default_asset_source: AssetSource = "mflux",
    seed: Optional[int] = None,
    plan_id: Optional[str] = None,
    max_retries: Optional[int] = None,
    asset_root: Optional[Path | str] = None,
) -> ContentPlan:
```
Behavior:
1. **Validate caller arguments before any LLM call** (raise `ValueError`):
   - `language` must be in `get_args(Language)` (`"tr"`, `"en"`).
   - `target_duration_sec` must be a finite number (not `bool`) within `[MIN_DURATION_SEC, MAX_DURATION_SEC]` (`10.0` to `15.0`).
   - If `scene_count is not None`: must be an `int` (not `bool`) within `[MIN_SCENES, MAX_SCENES]` (`2` to `4`).
   - `default_asset_source` must be in `get_args(AssetSource)` (`"mflux"`, `"local"`, `"ai_video"`).
   - If `seed is not None`: must be an `int` (not `bool`) and `>= 0`.
   - `effective_retries = self.max_retries if max_retries is None else max_retries`: must be an `int` (not `bool`) and `>= 1`.
   - If `plan_id is not None`: must be a non-blank `str`.
2. **Fail loudly when unconfigured**:
   - If `self.genai_client is None`: raise `ContentPlanGenerationError("Gemini client is not configured (set GEMINI_API_KEY or pass client)", attempts=0)`. Never fall back to static/stock content.
3. **Resolve defaults for the prompt**:
   - `resolved_theme = theme.strip() if isinstance(theme, str) and theme.strip() else random.choice(self.CONTENT_THEMES)`
   - `resolved_plan_id = plan_id if plan_id is not None else f"plan-{uuid.uuid4().hex[:12]}"`
   - `resolved_seed = seed if seed is not None else random.randint(0, 2**31 - 1)`
   - `resolved_asset_root = Path(asset_root) if asset_root is not None else self.asset_root`
4. **Prompt construction (`_build_content_plan_prompt`)**:
   - Request strict JSON matching `ContentPlan` with **no extra keys**:
     - `plan_id`, `language`, `duration_sec` (10.0–15.0, targeting `target_duration_sec`), `fps` (`30`), `width` (`1080`), `height` (`1920`), `seed`, `scenes`, `hook`, `caption`, `music_path` (`null`), `voiceover_text` (optional string or `null`), `voiceover_audio_path` (`null`), `accessibility_description` (optional string or `null`).
     - `scenes`: 2–4 ordered, contiguous, non-overlapping scenes (or exact `scene_count` when specified) starting at `0.0` and ending at `duration_sec`, each with `scene_id`, `start_sec`, `end_sec`, `duration_sec`, `visual_prompt`, `negative_prompt`, `asset_source` (defaulting to `default_asset_source`), `asset_path` (`null`), `motion_preset`, `transition`, `color_grade`, `on_screen_text`.
   - Include exact allowed enum values pulled from `get_args(...)`.
   - Bilingual instructions:
     - When `language == "tr"`: write `hook`, `caption`, `scenes[*].on_screen_text`, `voiceover_text`, and `accessibility_description` in natural, idiomatic Turkish preserving proper Turkish Unicode characters (`ğ, ü, ş, ı, İ, ö, ç`).
     - When `language == "en"`: write copy fields in crisp, idiomatic English.
   - Visual prompt guidance: write concrete, vertical 9:16 photographic/cinematic `visual_prompt` descriptions matched to the theme (diverse aesthetics; **no** forced animal/predator/fight visuals and **no** stock search queries) and explicit `negative_prompt` values excluding watermarks, embedded text, logos, distortion, and low-quality artifacts.
   - On retries (`previous_error` non-None), append a concise correction section showing the validation/parsing error from the previous attempt so Gemini can repair its JSON.
5. **Bounded retry loop (`1..effective_retries`)**:
   - Call:
     ```python
     response = self.genai_client.models.generate_content(
         model=self.model_name,
         contents=prompt,
         config={"response_mime_type": "application/json"},
     )
     ```
   - Extract `raw_text = getattr(response, "text", None)`. Reject empty/non-string responses with `ValueError`.
   - Strip optional markdown code fences (```` ```json ... ``` ```` or ```` ``` ... ``` ````) via a dedicated helper `_extract_json_text(raw_text)`.
   - Parse with `json.loads(...)` and verify top-level payload is a `dict`.
   - Validate via `ContentPlan.validate_with_asset_root(payload, resolved_asset_root)` when `resolved_asset_root is not None`, else `ContentPlan.model_validate(payload)`. Do **not** strip unknown keys or silently repair missing/bad fields — let Pydantic `extra="forbid"` reject them so invalid outputs retry cleanly.
   - Verify `plan.language == language`; if mismatched, raise `ValueError(f"Expected language {language!r}, got {plan.language!r}")` so it retries.
   - On success, log info with `plan_id`, `language`, scene count, `duration_sec`, and attempt number, and return `plan`.
   - On any exception (`json.JSONDecodeError`, `ValidationError`, `ValueError`, API/SDK exceptions): record the error string, log a warning, set `previous_error`, and retry until `effective_retries` attempts are exhausted.
   - On exhaustion, raise `ContentPlanGenerationError(..., attempts=effective_retries, errors=errors, last_error=last_exc) from last_exc`. Never return fallback content.

Update `create_gemini_generator` to forward optional keyword parameters to `GeminiContentGenerator`.

### 2. Harden `tests/conftest.py` `no_real_network`

Update the `autouse=True` `no_real_network(monkeypatch)` fixture in `tests/conftest.py` to block outbound calls across all three HTTP stacks without breaking client construction or URL parsing:

- **`requests`**:
  - Keep blocking `requests.request`, `requests.get`, `requests.post`, and additionally block `requests.Session.request` (covers `Session().get/post/put/delete/head/options/patch` and all top-level `requests.*` helpers).
- **`urllib` / `http.client`**:
  - Import `http.client` and `urllib.request`.
  - Patch `urllib.request.urlopen` and `urllib.request.OpenerDirector.open` to raise `AssertionError("a test tried to make a real network request via `urllib.request`")`.
  - Patch `http.client.HTTPConnection.connect` and `http.client.HTTPSConnection.connect` to raise `AssertionError("a test tried to make a real network request via `http.client`")`.
- **`httpx`** (used by `google-genai` and `python-telegram-bot`):
  - Import `httpx` inside `try / except ImportError`.
  - When available:
    - Patch sync top-level functions: `httpx.request`, `httpx.get`, `httpx.post`, `httpx.put`, `httpx.patch`, `httpx.delete`, `httpx.head`, `httpx.options`, `httpx.stream` with a sync `_httpx_boom` raising `AssertionError("a test tried to make a real network request via `httpx`")`.
    - Patch sync client/transport methods: `httpx.Client.send` and `httpx.HTTPTransport.handle_request` with `_httpx_boom`.
    - Patch async client/transport methods: `httpx.AsyncClient.send` and `httpx.AsyncHTTPTransport.handle_async_request` with an `async def _async_httpx_boom(*args, **kwargs)` raising `AssertionError("a test tried to make a real network request via `httpx`")`.

### 3. Add unit tests in `tests/unit/test_gemini_content_plan.py`

Follow the offline unit test conventions in `tests/unit/test_content_plan.py` and `tests/unit/test_asset_providers.py` (`from __future__ import annotations`, no network, deterministic mocked Gemini client):

1. **Valid `en` ContentPlan generation**:
   - Mocked Gemini client returns valid 3-scene 12.0s `en` JSON with `visual_prompt`, `negative_prompt`, `motion_preset`, `transition`, `color_grade`, `on_screen_text`, `hook`, `caption`, `asset_source="mflux"`.
   - Assert returned `ContentPlan` fields, single API call, `config={"response_mime_type": "application/json"}`, and prompt contains neither `video_search_terms` nor forced animal/fight keywords (`lion`, `tiger`, `shark`, `predator`, `boxer`).
2. **Valid `tr` ContentPlan generation with Turkish Unicode**:
   - Mocked Gemini client returns valid `tr` JSON (including markdown-fenced ```` ```json ... ``` ```` variant) containing `ğüşiöçİĞÜŞÖÇ` across `hook`, `caption`, `on_screen_text`, `voiceover_text`, `accessibility_description`.
   - Assert returned `ContentPlan.language == "tr"` and all Turkish Unicode characters are preserved verbatim (no ASCII mangling, no English hashtag injection).
3. **Retry recovery**:
   - Mocked Gemini client returns malformed JSON on attempt 1, schema-invalid JSON (e.g., containing forbidden `video_search_terms` or invalid `asset_source="pexels"` or timeline gap) on attempt 2, and valid `ContentPlan` JSON on attempt 3.
   - Assert 3 calls were made, retry prompts include feedback from the prior error, and the valid `ContentPlan` is returned.
4. **Retry exhaustion raises `ContentPlanGenerationError` with no fallback**:
   - Parametrized/separate tests for:
     - Malformed JSON every attempt (`max_retries=3` -> 3 calls -> raises `ContentPlanGenerationError` with `exc.attempts == 3`).
     - Schema-invalid JSON every attempt (e.g., `video_search_terms` extra field, `asset_source="pexels"`, `duration_sec=20.0`, 1 scene, path traversal `asset_path="../secret.png"` with `asset_root=tmp_path`).
     - Language mismatch (`"en"` returned when `"tr"` requested) across all attempts.
     - Empty response text across all attempts.
     - Mocked client raising an exception across all attempts.
     - Custom `max_retries=2` stops after exactly 2 calls.
5. **Unconfigured generator fails loudly**:
   - With `GEMINI_API_KEY` unset (and also with placeholder `"your_gemini_api_key_here"`), `GeminiContentGenerator()` constructs without error (`client is None`), and calling `generate_content_plan()` raises `ContentPlanGenerationError` with `attempts == 0` and no fallback.
6. **Invalid caller arguments raise `ValueError` without calling Gemini**:
   - Invalid `language="de"`, `target_duration_sec=5.0` / `20.0`, `scene_count=1` / `5`, `default_asset_source="pexels"`, `seed=-1` / `True`, `max_retries=0`.
7. **`no_real_network` enforcement tests**:
   - Verify outbound calls via `requests.get`, `requests.Session().get`, `urllib.request.urlopen`, `httpx.get`, `httpx.Client().get`, and `asyncio.run` with `httpx.AsyncClient().get` all raise `AssertionError`.

## Verification Commands

Run and record evidence for:
1. `git grep -n 'video_search_terms' -- src/services/gemini_content_generator.py` (expect empty output / exit code 1).
2. `python -m pytest -q tests/unit/test_gemini_content_plan.py` (expect exit code 0).
3. `python -m pytest -q` (expect exit code 0 across the full suite).
4. `python -m compileall -q src` (expect exit code 0).

