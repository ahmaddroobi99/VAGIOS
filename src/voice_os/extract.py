"""Key sentences of a text without a model: the fallback when no local model fits in memory.

Luhn's method (H. P. Luhn, "The Automatic Creation of Literature Abstracts",
IBM Journal of Research and Development, 1958): words that recur in the text,
other than common words, mark its subject, and a sentence dense in them is
representative. Each sentence scores (significant words)² / words, plus a
small bonus for coming early (Edmundson, "New Methods in Automatic
Extracting", JACM 1969, found position the strongest single cue). The best
few are returned in their original order, so the summary is the text's own
words: nothing is invented. Lines that look like menus or OCR noise (short,
or mostly non-words) are not candidates.
"""

from __future__ import annotations

import re
from collections import Counter

MIN_WORDS = 5
MAX_WORDS = 60
KEEP = 3
MAX_CHARS = 450

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"“(])")
_WORD = re.compile(r"[A-Za-z][A-Za-z'-]*")
_STOP = frozenset(
    "a about above after again all also am an and any are as at be because been before being below between both but "
    "by can could did do does doing down during each few for from further had has have having he her here hers him "
    "his how i if in into is it its itself just me more most my no nor not now of off on once only or other our ours "
    "out over own same she should so some such than that the their them then there these they this those through to "
    "too under until up use used using very was we were what when where which while who whom why will with would you "
    "your yours one two may can't don't it's".split()
)


def sentences(text: str) -> list[str]:
    found: list[str] = []
    for paragraph in re.split(r"\n\s*\n", text):
        flat = " ".join(paragraph.split())
        found.extend(part.strip() for part in _SENTENCE_END.split(flat) if part.strip())
    return found


def _words(sentence: str) -> list[str]:
    return [word.lower().strip("'-") for word in _WORD.findall(sentence)]


def _candidate(sentence: str) -> bool:
    tokens = sentence.split()
    if not MIN_WORDS <= len(tokens) <= MAX_WORDS:
        return False
    # A piece that starts in lower case is the tail of a sentence OCR broke across lines; a run of brackets is a
    # list or a table flattened into a line (both came out of a GitHub README on 2026-11-01).
    if not (sentence[0].isupper() or sentence[0].isdigit() or sentence[0] in "\"“("):
        return False
    if sum(sentence.count(mark) for mark in "([") > 2:
        return False
    # Menus, link lists and OCR noise are mostly not words.
    return len(_words(sentence)) >= 0.7 * len(tokens)


def key_sentences(text: str, keep: int = KEEP, max_chars: int = MAX_CHARS) -> list[str]:
    """Up to ``keep`` of the text's own sentences that best represent it, in their original order."""
    found = sentences(text)
    candidates = [(index, sentence) for index, sentence in enumerate(found) if _candidate(sentence)]
    if not candidates:
        return []
    counts = Counter(word for _, sentence in candidates for word in _words(sentence)
                     if word not in _STOP and len(word) > 2)
    significant = {word for word, count in counts.items() if count >= 2}
    scored: list[tuple[float, int, str]] = []
    for rank, (index, sentence) in enumerate(candidates):
        words = _words(sentence)
        hits = sum(1 for word in words if word in significant)
        lead = 0.5 if rank == 0 else 0.25 if rank < 3 else 0.0
        scored.append((hits * hits / max(len(words), 1) + lead, index, sentence))
    chosen: list[tuple[int, str]] = []
    total = 0
    for _score, index, sentence in sorted(scored, key=lambda item: (-item[0], item[1])):
        if len(chosen) >= keep:
            break
        if chosen and total + len(sentence) > max_chars:
            continue
        chosen.append((index, sentence))
        total += len(sentence)
    return [sentence for _index, sentence in sorted(chosen)]
