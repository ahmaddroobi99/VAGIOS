"""Spoken punctuation and small phrase helpers."""

from __future__ import annotations

import re

_SWAPS = (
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
    raw = " " + " ".join(text.split()) + " "
    lower = raw.lower()
    # Rebuild from the lowered form. Vosk already returns lowercase.
    for source, target in _SWAPS:
        lower = lower.replace(f" {source} ", f" {target} ")
    # Keep a spoken new line. str.strip() would delete a newline that is the whole phrase.
    lower = lower.strip(" \t")
    lower = re.sub(r"[ \t]+([.,!?;:])", r"\1", lower)
    lower = re.sub(r"[ \t]*\n[ \t]*", "\n", lower)
    lower = re.sub(r" {2,}", " ", lower)
    return _sentence_case(lower)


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
