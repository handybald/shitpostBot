# Plan — BOT-007

## Instructions for the developer (manager)

<!-- RUN-0039 · plan · manager · 2026-12-03T00:11:23+00:00 -->

## Acceptance criteria
1. `requirements.txt` has exactly one new line `google-genai>=1.0.0` in the `# LLM & AI` section, directly after `anthropic>=0.7.0`. No other line in the file changes.
2. `grep -rn "google-generativeai" src/` returns nothing (exit code 1).
3. `src/services/llm_provider.py` line ~466 now reads: `logger.warning("Gemini not available (install: pip install google-genai)")`. Nothing else in that file changes.
4. The diff touches only `requirements.txt` and `src/services/llm_provider.py`.

## Context (checked in the repo)
- `src/services/llm_provider.py:132` (`GeminiGenerator.__init__`) and `src/services/gemini_content_generator.py:100` both run `from google import genai` and call `genai.Client(api_key=...)`, then `client.models.generate_content(...)`. This is the new unified `google-genai` SDK; the `Client` API arrived in 1.x. That is why the floor is `>=1.0.0`, which also follows the file's `>=` style.
- The other install hints already name the right package: `llm_provider.py:136` and `gemini_content_generator.py:107`. Only line 466 (in the provider factory, `except ImportError:` branch) says `google-generativeai`.
- No other file outside `.venv`/`.git` mentions `google-generativeai`.

## Steps
1. Edit `requirements.txt`: under `# LLM & AI`, add `google-genai>=1.0.0` after `anthropic>=0.7.0`. Keep the existing blank-line and comment layout.
2. Edit `src/services/llm_provider.py`: change `pip install google-generativeai` to `pip install google-genai` in the warning string in the `if provider == "gemini":` block (the `except ImportError:` handler). Change nothing else.
3. Don't pin, upgrade or reorder any other dependency. Don't change the default LLM provider. Don't touch install.sh, README, .env or .venv.

## Verification to report (evidence in the result's `verification` items)
- Output of `grep -n "google-genai" requirements.txt`.
- Output and exit code of `grep -rn "google-generativeai" src/` (expect no output, exit 1).
- `git diff --stat` showing only the two files.
- Optional, only if your sandbox can reach the network: in a throwaway venv (not the repo's .venv), run `pip install "google-genai>=1.0.0"`, then `python -c "from google import genai; print(genai.Client)"`. If you can't run it, say so plainly; don't claim it passed.
- Optional: `python -m pytest -q` if it runs offline; report the result as it is.

## Human follow-ups
- Run `pip install -r requirements.txt` in the project venv (Python 3.12 per DEC-034), then confirm `python -c "from google import genai"` exits 0.
