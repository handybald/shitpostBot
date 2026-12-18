"""Line-derived scene image prompts and the no-text guard (BOT-036).

Pure helpers (no I/O) used by the Gemini planner to check that each
multi-scene ``visual_prompt`` depicts its on-screen line, and by the mflux
provider to keep readable text out of generated stills.
"""

from __future__ import annotations

import os
import re
from typing import TYPE_CHECKING, Iterable, Sequence

if TYPE_CHECKING:  # pragma: no cover - typing only (avoids a circular import)
    from src.content_plan.models import VisualAnchor

__all__ = [
    "DEFAULT_NO_TEXT_NEGATIVE",
    "DEFAULT_NO_TEXT_POSITIVE",
    "GENERIC_TERMS",
    "MIN_VISUAL_PROMPT_WORDS",
    "TEXT_TERMS",
    "anchor_clause",
    "apply_no_text_guard",
    "compose_scene_prompt",
    "find_text_terms",
    "is_generic_phrase",
    "validate_distinct_prompts",
    "validate_scene_image_prompt",
]

MIN_VISUAL_PROMPT_WORDS = 8
MAX_LINE_KEYWORDS = 4

# Generic "aesthetic" filler that produced images unrelated to their line
# (e.g. foggy rooftop / marble bust / neon street for three stoic lines).
# Keyword lists and anchor subjects made only of these words are rejected.
GENERIC_TERMS: frozenset[str] = frozenset(
    {
        "aesthetic",
        "atmospheric",
        "atmosphere",
        "moody",
        "mood",
        "cinematic",
        "vibe",
        "vibes",
        "abstract",
        "scene",
        "image",
        "shot",
        "beautiful",
        "dramatic",
        "epic",
        "background",
        "landscape",
        "city",
        "street",
        "rooftop",
        "fog",
        "foggy",
        "neon",
        "bust",
        "statue",
        "success",
        "mindset",
        "motivation",
    }
)

# Words/phrases that make diffusion models draw (usually garbled) text.
TEXT_TERMS: frozenset[str] = frozenset(
    {
        "text",
        "sign",
        "signs",
        "signage",
        "neon sign",
        "billboard",
        "poster",
        "letters",
        "lettering",
        "words",
        "quote",
        "caption",
        "headline",
        "logo",
        "banner",
        "book title",
        "newspaper",
        "screen text",
        "typography",
        "graffiti",
    }
)

DEFAULT_NO_TEXT_POSITIVE = "No text, no letters, no signs, no logos anywhere in the image."
DEFAULT_NO_TEXT_NEGATIVE: tuple[str, ...] = (
    "text",
    "letters",
    "words",
    "signs",
    "signage",
    "logos",
    "watermark",
    "captions",
    "typography",
    "numbers",
)

_STOPWORDS: frozenset[str] = frozenset(
    {"a", "an", "the", "of", "with", "in", "on", "at", "and", "or", "to", "for", "by"}
)
_NEGATORS: frozenset[str] = frozenset({"no", "without", "not", "never", "zero", "free"})
_NEGATION_WINDOW = 3
_WORD_RE = re.compile(r"[^\W_]+(?:'[^\W_]+)?", flags=re.UNICODE)
_CLAUSE_BREAK_RE = re.compile(r"[.,;:!?()\[\]]")
_MIN_PREFIX = 4
# Longest phrases first so "neon sign" wins over "sign" at the same position.
_TEXT_TERM_RE = re.compile(
    r"(?<![^\W_])("
    + "|".join(
        re.escape(term).replace(r"\ ", r"\s+")
        for term in sorted(TEXT_TERMS, key=len, reverse=True)
    )
    + r")(?![^\W_])",
    flags=re.IGNORECASE | re.UNICODE,
)


def _words(text: str) -> list[str]:
    return [word.casefold() for word in _WORD_RE.findall(text)]


def _normalise(text: str) -> str:
    return " ".join(text.casefold().split())


def is_generic_phrase(text: str) -> bool:
    """True when ``text`` holds no content word outside ``GENERIC_TERMS``."""
    content = [word for word in _words(text) if word not in _STOPWORDS]
    return all(word in GENERIC_TERMS for word in content)


def _is_negated(text: str, start: int) -> bool:
    clause = _CLAUSE_BREAK_RE.split(text[:start])[-1]
    preceding = _words(clause)[-_NEGATION_WINDOW:]
    return any(word in _NEGATORS for word in preceding)


def find_text_terms(text: str) -> list[str]:
    """Return text-bearing terms requested by ``text`` (negated mentions skipped)."""
    found: list[str] = []
    for match in _TEXT_TERM_RE.finditer(text):
        if _is_negated(text, match.start()):
            continue
        term = " ".join(match.group(1).casefold().split())
        if term not in found:
            found.append(term)
    return found


def _contains_phrase(text: str, phrase: str) -> bool:
    phrase_words = _words(phrase)
    words = _words(text)
    size = len(phrase_words)
    if size == 0:
        return False
    return any(words[i : i + size] == phrase_words for i in range(len(words) - size + 1))


def _word_matches_prefix(keyword: str, word: str) -> bool:
    """Equal words, or a shared stem-like prefix (>= 4 chars, at most 2 trailing
    chars of the shorter word differ), e.g. silent~silence, promise~promises."""
    if keyword == word:
        return True
    shared = len(os.path.commonprefix((keyword, word)))
    shorter = min(len(keyword), len(word))
    return shared >= max(_MIN_PREFIX, shorter - 2)


def _keyword_in_line(keyword: str, line: str) -> bool:
    keyword_words = _words(keyword)
    if len(keyword_words) != 1:
        return _contains_phrase(line, keyword)
    return any(_word_matches_prefix(keyword_words[0], word) for word in _words(line))


def validate_scene_image_prompt(
    *,
    visual_prompt: str,
    on_screen_text: object,
    line_keywords: object,
    language: str,
    scene_id: str = "scene",
) -> None:
    """Raise ``ValueError`` unless the scene prompt concretely depicts its line."""
    label = f"Scene {scene_id!r}"
    if not isinstance(on_screen_text, str) or not on_screen_text.strip():
        raise ValueError(
            f"{label}: on_screen_text must be a non-blank line in multi-scene plans"
        )
    if not isinstance(line_keywords, list) or not line_keywords:
        raise ValueError(
            f"{label}: line_keywords must be a non-empty list of 1-{MAX_LINE_KEYWORDS} "
            "English words naming the concrete concepts of its on_screen_text"
        )
    if len(line_keywords) > MAX_LINE_KEYWORDS:
        raise ValueError(
            f"{label}: line_keywords must hold at most {MAX_LINE_KEYWORDS} words "
            f"(got {len(line_keywords)})"
        )
    if any(not isinstance(item, str) or not item.strip() for item in line_keywords):
        raise ValueError(f"{label}: line_keywords must contain only non-blank strings")
    keywords = [_normalise(item) for item in line_keywords]
    if all(is_generic_phrase(item) for item in keywords):
        raise ValueError(
            f"{label}: line_keywords {keywords!r} are generic filler; name the concrete "
            f"concepts of the line {on_screen_text!r}"
        )
    if not isinstance(visual_prompt, str) or not visual_prompt.strip():
        raise ValueError(f"{label}: visual_prompt must not be blank")
    word_count = len(_words(visual_prompt))
    if word_count < MIN_VISUAL_PROMPT_WORDS:
        raise ValueError(
            f"{label}: visual_prompt must have at least {MIN_VISUAL_PROMPT_WORDS} words "
            f"(got {word_count})"
        )
    if not any(_contains_phrase(visual_prompt, keyword) for keyword in keywords):
        raise ValueError(
            f"{label}: visual_prompt must literally depict its line and contain at least "
            f"one of its line_keywords {keywords!r} as a whole word"
        )
    if language == "en" and not any(
        _keyword_in_line(keyword, on_screen_text) for keyword in keywords
    ):
        raise ValueError(
            f"{label}: none of the line_keywords {keywords!r} occurs in its "
            f"on_screen_text {on_screen_text!r}"
        )
    text_terms = find_text_terms(visual_prompt)
    if text_terms:
        raise ValueError(
            f"{label}: visual_prompt must not request readable text or text-bearing "
            f"objects (found {text_terms!r})"
        )


def validate_distinct_prompts(prompts: Iterable[str]) -> None:
    """Raise ``ValueError`` if two prompts are identical after normalisation."""
    seen: set[str] = set()
    for prompt in prompts:
        key = _normalise(prompt)
        if key in seen:
            raise ValueError(
                "Every scene needs its own visual_prompt; duplicate prompt: " f"{prompt!r}"
            )
        seen.add(key)


def anchor_clause(anchor: "VisualAnchor") -> str:
    """Shared visual-anchor clause appended to every scene prompt of a reel."""
    return (
        f"Recurring subject: {anchor.subject}. Colour palette: {anchor.palette}. "
        f"Lighting: {anchor.lighting}. Style: {anchor.style}. Vertical 9:16 frame."
    )


def compose_scene_prompt(image_prompt: str, anchor: "VisualAnchor") -> str:
    """Line-specific prompt + the reel's shared anchor clause (idempotent)."""
    clause = anchor_clause(anchor)
    if clause in image_prompt:
        return image_prompt
    return f"{image_prompt.rstrip('. ')}. {clause}"


def _split_terms(negative_prompt: str) -> list[str]:
    return [term.strip() for term in negative_prompt.split(",") if term.strip()]


def apply_no_text_guard(
    prompt: str,
    negative_prompt: str,
    *,
    positive: str = DEFAULT_NO_TEXT_POSITIVE,
    negative_terms: Sequence[str] = DEFAULT_NO_TEXT_NEGATIVE,
) -> tuple[str, str]:
    """Append the no-text clause and merge no-text negative terms (idempotent)."""
    prompt = prompt.strip()
    positive = positive.strip()
    if positive and positive.casefold() not in prompt.casefold():
        prompt = f"{prompt.rstrip('. ')}. {positive}" if prompt else positive
    terms: list[str] = []
    seen: set[str] = set()
    for term in [*_split_terms(negative_prompt), *negative_terms]:
        term = term.strip()
        if term and term.casefold() not in seen:
            terms.append(term)
            seen.add(term.casefold())
    return prompt, ", ".join(terms)
