"""Spoken punctuation and small phrase helpers."""

from __future__ import annotations

import re

# A spoken "bullet point" starts a list item: a new line, then "- " (SPEC 2.3.3). The mark stands in for the dash until
# the spaces are tidied, so the space after the dash is kept; it is a private-use character speech never gives.
_ITEM = "\ue000"

_SWAPS = (
    ("bullet point", "\n" + _ITEM),
    ("exclamation mark", "!"),
    ("exclamation point", "!"),
    ("question mark", "?"),
    ("full stop", "."),
    ("new paragraph", "\n\n"),
    ("new line", "\n"),
    ("period", "."),
    ("comma", ","),
    ("colon", ":"),
    ("semicolon", ";"),
)

_NUMBERS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
}


def normalize(text: str) -> str:
    return " ".join(text.lower().replace("-", " ").split())


def number_word(token: str) -> int | None:
    token = token.lower()
    if token.isdigit():
        return int(token)
    return _NUMBERS.get(token)


def apply_punctuation(text: str) -> str:
    """Turn dictation words into punctuation and sentence case."""
    raw = re.sub(r"[ \t]+", " ", text.replace(_ITEM, "")).strip(" \t")
    for source, target in _SWAPS:
        raw = re.sub(r"(?<!\w)" + re.escape(source) + r"(?!\w)",
                     target, raw, flags=re.IGNORECASE)
    raw = re.sub(r"[ \t]+([.,!?;:])", r"\1", raw)
    raw = re.sub(r"[ \t]*\n[ \t]*", "\n", raw)
    raw = re.sub(r" {2,}", " ", raw).strip(" \t")
    raw = re.sub(r"\bi\b", "I", raw)
    return re.sub(_ITEM + " ?", "- ", _sentence_case(raw))


def _sentence_case(text: str) -> str:
    chars = list(text)
    cap = True
    for i, char in enumerate(chars):
        if char.isspace():
            continue
        if cap and char.isalpha():
            chars[i] = char.upper()
            cap = False
        elif char in ".!?":
            cap = True
        elif char not in "\"'(":
            cap = False
    return "".join(chars)


def join_spoken(text: str) -> str:
    return " ".join(text.split())
