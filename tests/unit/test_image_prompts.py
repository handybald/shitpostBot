"""Pure helpers for line-derived scene prompts and the no-text guard (BOT-036)."""

from __future__ import annotations

import pytest

from src.content_plan.image_prompts import (
    DEFAULT_NO_TEXT_NEGATIVE,
    DEFAULT_NO_TEXT_POSITIVE,
    apply_no_text_guard,
    compose_scene_prompt,
    find_text_terms,
    is_generic_phrase,
    validate_distinct_prompts,
    validate_scene_image_prompt,
)
from src.content_plan.models import VisualAnchor

ANCHOR = VisualAnchor(
    subject="a lean man in a charcoal hoodie",
    palette="muted slate blue",
    lighting="soft dawn light",
    style="35mm film photo",
)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("A man under a neon sign at night", ["neon sign"]),
        ("A billboard and a POSTER on a wall", ["billboard", "poster"]),
        ("A man reading a newspaper", ["newspaper"]),
        ("Graffiti covered bridge", ["graffiti"]),
        ("A man on a pier, no text, no signs or logos", []),
        ("A man without text on his shirt", []),
        ("A man holds a sign; no text anywhere", ["sign"]),
        ("A man signing a contract quietly", []),  # whole words only
        ("Context and textures of old stone", []),
    ],
)
def test_find_text_terms(text: str, expected: list[str]) -> None:
    assert find_text_terms(text) == expected


@pytest.mark.parametrize(
    "text, generic",
    [
        ("aesthetic", True),
        ("a cinematic moody statue", True),
        ("the neon city street", True),
        ("a lean man", False),
        ("storm", False),
    ],
)
def test_is_generic_phrase(text: str, generic: bool) -> None:
    assert is_generic_phrase(text) is generic


def _validate(**overrides: object) -> None:
    kwargs: dict[str, object] = dict(
        visual_prompt="The man stands calmly on a wet pier as a violent storm rolls in",
        on_screen_text="You can't control the storm.",
        line_keywords=["storm", "control"],
        language="en",
    )
    kwargs.update(overrides)
    validate_scene_image_prompt(**kwargs)  # type: ignore[arg-type]


def test_valid_scene_prompt_passes() -> None:
    _validate()
    _validate(on_screen_text="Fırtınayı kontrol edemezsin.", language="tr")
    _validate(line_keywords=["controlled"], on_screen_text="Stay in control.",
              visual_prompt="The man stays controlled and still as a violent storm rolls in")


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"on_screen_text": None}, "on_screen_text"),
        ({"line_keywords": None}, "non-empty list"),
        ({"line_keywords": ["a", "b", "c", "d", "e"]}, "at most 4"),
        ({"line_keywords": ["storm", " "]}, "non-blank strings"),
        ({"line_keywords": ["moody", "epic"]}, "generic filler"),
        ({"visual_prompt": "A violent storm"}, "at least 8 words"),
        ({"visual_prompt": "The man stands calmly on a wet pier at dusk alone"}, "line_keywords"),
        ({"line_keywords": ["pier"]}, "occurs in its on_screen_text"),
        ({"visual_prompt": "The man holds a sign about the storm on a wet pier"}, "sign"),
    ],
)
def test_invalid_scene_prompt_rules(overrides: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        _validate(**overrides)


def test_keyword_in_line_rule_is_english_only() -> None:
    _validate(line_keywords=["pier"], language="tr",
              visual_prompt="The man stands calmly on a wet pier as a violent storm rolls in")


def test_validate_distinct_prompts() -> None:
    validate_distinct_prompts(["a b", "a c"])
    with pytest.raises(ValueError, match="duplicate"):
        validate_distinct_prompts(["A  man on a pier", " a man ON a pier "])


def test_compose_scene_prompt_is_deterministic_and_idempotent() -> None:
    composed = compose_scene_prompt("The man on a pier. ", ANCHOR)
    assert composed == (
        "The man on a pier. Recurring subject: a lean man in a charcoal hoodie. "
        "Colour palette: muted slate blue. Lighting: soft dawn light. "
        "Style: 35mm film photo. Vertical 9:16 frame."
    )
    assert compose_scene_prompt(composed, ANCHOR) == composed


def test_no_text_guard_merges_and_dedupes() -> None:
    prompt, negative = apply_no_text_guard("A man on a pier.", "blurry, Text, blurry")
    assert prompt == "A man on a pier. " + DEFAULT_NO_TEXT_POSITIVE
    terms = negative.split(", ")
    assert terms[:2] == ["blurry", "Text"]
    assert len(terms) == len({term.casefold() for term in terms})
    assert {term.casefold() for term in terms} >= set(DEFAULT_NO_TEXT_NEGATIVE)
    assert apply_no_text_guard(prompt, negative) == (prompt, negative)


def test_no_text_guard_custom_terms_and_empty_inputs() -> None:
    assert apply_no_text_guard("", "", positive="No writing.", negative_terms=("glyphs",)) == (
        "No writing.",
        "glyphs",
    )
