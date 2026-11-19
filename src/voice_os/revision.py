"""Bounded local typography corrections; no semantic or grammar model.

Uses ordered regular-expression substitutions, not language inference. Numbers,
proper-name case and vocabulary are retained. Document contents remain data.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Revision:
    window_id: int
    original: str
    proposed: str
    expires: float
    # The approved replace_text decision whose replacement this revision is, once it was made (GATE-2's E7): the undo
    # names it and its grant is derived from it, so what is restored and what is named cannot diverge (fix round 1).
    decision_id: str = ""


def cleanup(text: str) -> str:
    """Normalize horizontal spacing and sentence initials without lowercasing."""
    result = re.sub(r'[ \t]+', ' ', text)
    result = re.sub(r' +([,.;:!?])', r'\1', result)
    result = re.sub(r'(?<=[,;!?])(?=[A-Za-z])', ' ', result)
    result = re.sub(r'\bi\b', 'I', result)
    result = re.sub(r'(^|[.!?][ \t]+|\n)([a-z])',
                    lambda match: match[1] + match[2].upper(), result)
    return result


def replace_words(text: str, old: str, new: str) -> str:
    """Replace whole phrases literally; replacement text cannot be a regex."""
    return re.sub(r'(?<!\w)' + re.escape(old) + r'(?!\w)',
                  lambda _match: new, text, flags=re.IGNORECASE)
