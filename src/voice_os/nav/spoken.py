"""Names as they are heard, and the one a heard name means: an extension, a setting key, a choice, a theme.

A name becomes its spoken form: lower-case words, camelCase and digits split, every other mark a space
("typeCheckingMode" → "type checking mode", "GitLens" → "git lens", "Papirus-Dark" → "papirus dark"). A heard name
matches a candidate's forms in three ranks, best first:

0. the same words, or the same letters once the spaces are gone ("gitlens" is "git lens");
1. the heard words as a run of the form's words ("pylance" in "vscode pylance", "type checking mode" at the end of
   "python analysis type checking mode");
2. sounding alike: the word sequences aligned by a weighted edit distance (Wagner and Fischer, 1974) whose
   substitution cost is voice_os.fuzzy.word_cost (a Metaphone sound key with voicing pairs merged, plus the letters'
   Ratcliff/Obershelp distance), at most FUZZY_MAX per word; or the words run together sounding alike ("pie lance"
   is "pylance").

Only the best rank counts, and every candidate in it is returned: one is the answer, several are a question for the
person (the pack says them, numbered), none is "no such name". Nothing here acts or decides a tier.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")

FUZZY_MAX = 0.3
# Words that cost less to add or drop: they carry no name.
_SMALL = frozenset({"the", "a", "an", "of", "for", "and", "my", "vs", "code", "vscode", "extension"})


def words(text: str) -> str:
    """A name in spoken form: "typeCheckingMode" → "type checking mode"; "C_Cpp" → "c cpp"."""
    split = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])|(?<=[A-Za-z])(?=\d)|(?<=\d)(?=[A-Za-z])", " ",
                   text)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", split.casefold()).split())


@dataclass(frozen=True)
class Picked(Generic[T]):
    """The candidates of the best rank (0, 1, 2), in the order given; empty when nothing matched."""

    rank: int
    found: tuple[T, ...]

    @property
    def one(self) -> T | None:
        return self.found[0] if len(self.found) == 1 else None


def _cost_table() -> Callable[[str, str], float]:
    from voice_os.fuzzy import word_cost

    return word_cost


def aligned(heard: Sequence[str], known: Sequence[str], cost: Callable[[str, str], float]) -> float:
    """The weighted edit distance between two word sequences, per word of the longer (Wagner and Fischer, 1974)."""
    if not heard or not known:
        return 1.0
    row = [0.0]
    for word in known:
        row.append(row[-1] + (0.4 if word in _SMALL else 1.0))
    for left in heard:
        drop = 0.4 if left in _SMALL else 1.0
        previous, row[0] = row[0], row[0] + drop
        for index, right in enumerate(known, 1):
            add = 0.4 if right in _SMALL else 1.0
            current = min(row[index] + drop, row[index - 1] + add, previous + cost(left, right))
            previous, row[index] = row[index], current
    return row[-1] / max(len(heard), len(known))


def _run(heard: list[str], form: list[str]) -> bool:
    size = len(heard)
    return any(form[start:start + size] == heard for start in range(len(form) - size + 1))


def rank(heard: str, form: str, cost: Callable[[str, str], float] | None = None) -> int | None:
    """How well a heard name matches one spoken form: 0, 1, 2 or None."""
    said, known = heard.split(), form.split()
    if not said or not known:
        return None
    if said == known or "".join(said) == "".join(known):
        return 0
    if _run(said, known):
        return 1
    if cost is not None and (aligned(said, known, cost) <= FUZZY_MAX
                             or cost("".join(said), "".join(known)) <= FUZZY_MAX):
        return 2
    return None


def pick(heard: str, candidates: Sequence[tuple[T, Sequence[str]]], *, fuzzy: bool = True) -> Picked[T]:
    """The candidates whose spoken forms match ``heard`` best (see the module's ranks)."""
    said = words(heard)
    spoken = [(item, [words(form) for form in forms]) for item, forms in candidates]
    # The sound-alike pass runs only when no candidate matched by its words: it is the slow one.
    for cost in (None, _cost_table() if fuzzy else None):
        best: dict[int, list[T]] = {}
        for item, forms in spoken:
            ranks = [found for found in (rank(said, form, cost) for form in forms) if found is not None]
            if ranks:
                best.setdefault(min(ranks), []).append(item)
        if best:
            top = min(best)
            return Picked(top, tuple(dict.fromkeys(best[top])))
        if not fuzzy:
            break
    return Picked(3, ())


_ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8,
             "ninth": 9, "tenth": 10}
_NUMBERS = {"one": 1, "two": 2, "to": 2, "too": 2, "three": 3, "four": 4, "for": 4, "five": 5, "six": 6, "seven": 7,
            "eight": 8, "nine": 9, "ten": 10}


def chosen_number(heard: str) -> int | None:
    """"number two", "the second one", "the second", "two": the place of an option just said; None for a name."""
    text = " ".join(heard.split())
    found = re.fullmatch(r"(?P<lead>number |option )?(?P<n>[a-z]+|\d{1,2})", text)
    if found:
        value = found.group("n")
        if value.isdigit():
            return int(value)
        # "to", "too" and "for" are numbers only after "number": "number to" is heard for "number two".
        if value in _NUMBERS and (found.group("lead") or value not in {"to", "too", "for"}):
            return _NUMBERS[value]
    found = re.fullmatch(r"(?:the )?(?P<n>[a-z]+)(?: one)?", text)
    if found and found.group("n") in _ORDINALS:
        return _ORDINALS[found.group("n")]
    return None
