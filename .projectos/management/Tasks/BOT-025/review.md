# Reviews — BOT-025

## review_approved

<!-- RUN-0072 · acceptance · qa · 2026-12-06T00:37:45+00:00 -->

BOT-025 meets all five acceptance criteria. No `video_search_terms` remain in gemini_content_generator.py. The new tests pass (45 passed), and so does the full suite (387 passed). Invalid LLM output is retried up to max_retries and then raises ContentPlanGenerationError, with no stock fallback. no_real_network now blocks requests (including Session), urllib.request, http.client and httpx (sync and async). One medium issue the plan accepted: BotOrchestrator still calls the removed generator methods. When a Gemini key is configured, AI reel generation fails until BOT-026 rewires it.

### Findings

- [medium] BotOrchestrator still calls the removed GeminiContentGenerator.generate_content_idea (:335, :580) and generate_two_part_quote (:554). With a Gemini key configured, AI reel generation raises AttributeError; it is caught per reel at :515, so those reels are skipped. generate_two_part_content fails whether or not a key is set. The approved plan defers this to BOT-026, and no test covers it. (`src/controllers/orchestrator.py`)
- [low] The Turkish Unicode test string 'ğüşiöçİĞÜŞÖÇ' does not include the dotless 'ı', which the prompt explicitly asks Gemini to preserve. (`tests/unit/test_gemini_content_plan.py`)
- [info] A stale docstring in content_downloader.py:552-555 still mentions the removed ContentSuggestion. It should be cleaned up under BOT-027. (`src/services/content_downloader.py`)

### Acceptance criteria

- PASS: git grep -n 'video_search_terms' -- src/services/gemini_content_generator.py prints nothing — Ran the command: empty stdout, exit=1.
- PASS: Unit tests with mocked Gemini client pass for valid tr (with Turkish Unicode) and en ContentPlan responses — test_generate_valid_en_content_plan checks the ContentPlan fields, a single call, the JSON mime config, and that the prompt contains no animal or search-term words. test_generate_valid_tr_content_plan_preserves_turkish_unicode (plain and fenced) checks that 'ğüşiöçİĞÜŞÖÇ' survives in hook, caption, on_screen_text, voiceover_text and accessibility_description, and that no English hashtags are added. Both pass in the 45-passed run.
- PASS: Unit test verifies invalid LLM JSON is retried up to max_retries then raises ContentPlanGenerationError with no stock fallback — test_exhausted_malformed_json_raises_content_plan_generation_error asserts attempts==3, 3 errors, last_error is a JSONDecodeError, and 3 calls. Further tests cover schema-invalid payloads (7 parametrized cases, including video_search_terms and pexels), language mismatch, scene-count mismatch, empty responses, client exceptions, and a custom max_retries of 2 or 1. In the code (gemini_content_generator.py generate_content_plan), the loop ends in `raise ContentPlanGenerationError`; there is no fallback return path.
- PASS: tests/conftest.py no_real_network blocks outbound urllib/httpx calls in addition to requests — The conftest diff patches requests.request/get/post and Session.request, urllib.request.urlopen and OpenerDirector.open, HTTP(S)Connection.connect, the httpx top-level helpers, Client.send, HTTPTransport.handle_request, AsyncClient.send and AsyncHTTPTransport.handle_async_request. test_no_real_network_blocks_requests_urllib_and_httpx asserts each of these raises, and it passes.
- PASS: python -m pytest -q tests/unit/test_gemini_content_plan.py exits 0 — .venv/bin/python -m pytest -q tests/unit/test_gemini_content_plan.py → '45 passed, 1 warning', exit 0.
- PASS: Plan: full suite python -m pytest -q exits 0 (no regressions) — .venv/bin/python -m pytest -q → '387 passed, 298 warnings'. The orchestrator paths that call the removed methods have no tests (see the medium finding).

## review_approved

<!-- RUN-0072 · evaluation · manager · 2026-12-06T00:38:47+00:00 -->

Approved BOT-025: GeminiContentGenerator is cleanly refactored to emit validated bilingual ContentPlan JSON with bounded retries and no stock fallback, conftest.py no_real_network blocks requests/urllib/http.client/httpx, all 5 acceptance criteria are verified, and deterministic verification (including full pytest suite and compileall) exited 0.

### Findings

- [medium] BotOrchestrator still calls removed GeminiContentGenerator.generate_content_idea (:335, :580) and generate_two_part_quote (:554); instantiation at :86 still succeeds, and rewiring BotOrchestrator is explicitly deferred to BOT-026 per the approved plan, but legacy AI reel generation paths will raise AttributeError until BOT-026 lands. (`src/controllers/orchestrator.py`)
- [low] turkish_chars at line 218 ('ğüşiöçİĞÜŞÖÇ') contains dotted 'i' rather than dotless 'ı'; dotless 'ı' still appears in the test payload strings (e.g., 'sabahlarında', 'Dış', 'Boğaz kıyısı') but is not directly checked by the turkish_chars substring assertions. (`tests/unit/test_gemini_content_plan.py`)
- [info] download_content_for_idea (:546-568) still references the removed ContentSuggestion and video_search_terms in docstring/code; removal is tracked under BOT-027. (`src/services/content_downloader.py`)

### Acceptance criteria

- PASS: git grep -n 'video_search_terms' -- src/services/gemini_content_generator.py prints nothing — Inspected src/services/gemini_content_generator.py (lines 1-488) in full: zero occurrences of 'video_search_terms' in code, prompts, comments, or docstrings. QA acceptance review also ran the grep command and confirmed empty stdout (exit 1).
- PASS: Unit tests with mocked Gemini client pass for valid tr (with Turkish Unicode) and en ContentPlan responses — tests/unit/test_gemini_content_plan.py defines test_generate_valid_en_content_plan (:172-211) and parametrized test_generate_valid_tr_content_plan_preserves_turkish_unicode (:214-293, plain and fenced JSON) using _FakeGeminiClient; deterministic verification `.venv/bin/python -m pytest -q` exited 0 (QA reported 45 passed in test_gemini_content_plan.py).
- PASS: Unit test verifies invalid LLM JSON is retried up to max_retries then raises ContentPlanGenerationError with no stock fallback — src/services/gemini_content_generator.py (:272-342) retries 1..effective_retries and raises ContentPlanGenerationError on exhaustion with no fallback path. tests/unit/test_gemini_content_plan.py (:301-565) covers recovery on retry and exhaustion raising ContentPlanGenerationError for malformed JSON, non-object JSON, 7 schema-invalid cases (including video_search_terms, pexels, duration, scenes, timeline gap, path traversal), language/scene_count mismatch, empty responses, client exceptions, custom max_retries, and unconfigured generator; deterministic pytest exited 0.
- PASS: tests/conftest.py no_real_network blocks outbound urllib/httpx calls in addition to requests — tests/conftest.py (:119-179) patches requests (request, get, post, Session.request), urllib.request (urlopen, OpenerDirector.open), http.client (HTTPConnection.connect, HTTPSConnection.connect), and httpx (top-level helpers, Client.send, HTTPTransport.handle_request, AsyncClient.send, AsyncHTTPTransport.handle_async_request). Verified by test_no_real_network_blocks_requests_urllib_and_httpx (:635-660) passing in `.venv/bin/python -m pytest -q` (exit 0).
- PASS: python -m pytest -q tests/unit/test_gemini_content_plan.py exits 0 — Deterministic verification `.venv/bin/python -m pytest -q` exited 0 and `.venv/bin/python -m compileall -q src main.py` exited 0; QA acceptance review also confirmed `.venv/bin/python -m pytest -q tests/unit/test_gemini_content_plan.py` exited 0 (45 passed) and full suite exited 0 (387 passed).
