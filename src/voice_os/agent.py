"""Several commands in one breath, split into steps that run one at a time.

The recognizer gives no commas: "open firefox navigate to git hub find my
classroom os repository and open its read me". A split happens before a
command verb, and only where the words before it already form a command. A
search keeps its words unless they follow "and" or "then", or the next words
are a fixed control phrase after a finished query, so "search you tube for how
to pause the video" stays one search. If any piece is not a command, nothing is split. Each step then runs
through the normal path with its own permission check and verification.
"""

from __future__ import annotations

import re

_VERBS = (
    "open",
    "go to",
    "navigate to",
    "search",
    "find",
    "play",
    "pause",
    "scroll",
    "read",
    "switch to",
    "return to",
    "go back",
    "skip",
    "volume",
    "mute",
    "new tab",
    "close",
    "explain",
    "maximize",
    "minimize",
    "restore",
    "next",
    "previous",
    "start dictation",
    "show",
    "turn",
    "click",
    "press",
    "tap",
    "copy",
    "examine",
    "analyze",
    "review",
    "run",
    "propose",
    "summarize",
    "fix",
    "write",
    "create",
    # The owner's directive (batch asked-skills): "open my project in vs code, check the git status, run the tests".
    "check",
)
_JOINERS = frozenset({"and", "then", "also"})
# One phrase that means two commands in a row: each part still runs and is checked on its own.
COMPOUNDS: dict[str, tuple[str, ...]] = {
    **{f"summarize {which} {name}": ("open its read me", "summarize this page")
       for which in ("its", "the") for name in ("read me", "readme")},
    **{f"read {which} {name}": ("open its read me", "read this page")
       for which in ("its", "the") for name in ("read me", "readme")},
}
# A search takes every word after "for", so a sentence that goes on is split before the next command. The popular
# sites' searches (voice_os.webcatalog) too: "search reddit for cats and open the first result" is two steps.
_SEARCHES = frozenset({"search_site", "search_web", "search_maps", "search_github", "search_approved_files",
                       "search_web_site"})
# A search that ends on one of these is still asking: "search for how to pause the video".
_DANGLING = frozenset({"how", "to", "for", "about", "of", "the", "a", "an", "with", "in", "on", "what", "why", "is", "can", "i"})


def _verb_at(tokens: list[str], index: int) -> bool:
    return any(tokens[index : index + len(verb.split())] == verb.split() for verb in _VERBS)


def _trim(tokens: list[str]) -> str:
    words = list(tokens)
    while words and words[-1] in _JOINERS:
        words.pop()
    while words and words[0] in _JOINERS:
        words.pop(0)
    return " ".join(words)


def is_step(phrase: str) -> bool:
    """True when the phrase alone is a command Voice OS can run."""
    from voice_os.apps import resolve_app
    from voice_os.parse import is_command_phrase, parse, strip_aios

    text = strip_aios(phrase)
    if not text:
        return False
    if text.lower() in COMPOUNDS:
        return True
    if is_command_phrase(text):
        return True
    command = parse(text)
    if command.name == "open_app":
        return resolve_app(command.target) is not None
    return command.kind in {"action", "control", "refuse", "start_writing"}


def _unknown_open(phrase: str) -> bool:
    """An open of a name Voice OS does not know (an installed app or a site found on the web, voice_os.webplace).
    Said alone it is a command; inside a longer sentence those words may be anything ("search for cats and open the
    door"), so a sentence is never split at one."""
    from voice_os.parse import parse, strip_aios

    return parse(strip_aios(phrase)).name in {"open_web_place", "open_installed_app"}


def starts_command(phrase: str) -> bool:
    """True when the words begin with a command verb and are a command on their own ("open firefox")."""
    tokens = phrase.split()
    return bool(tokens) and _verb_at(tokens, 0) and is_step(phrase) and not _unknown_open(phrase)


def _is_search(phrase: str) -> bool:
    from voice_os.parse import parse

    command = parse(phrase)
    # "search the web for" is a listed phrase that waits for its words, so it is a search too.
    return command.name in _SEARCHES or (phrase.startswith("search ") and command.kind not in {"action", "control"})


def _is_fixed(phrase: str) -> bool:
    from voice_os.controls import control_command

    return control_command(phrase) is not None


def split_steps(text: str) -> list[str]:
    """The steps in ``text``, or ``[text]`` when it is one command or not a clean list."""
    # Typed sentences have commas; speech has none. Either way the words decide.
    text = " ".join(re.sub(r"[,;.!?](?=\s|$)", " ", text).split())
    from voice_os.parse import sentence_slips, strip_aios

    text = sentence_slips(text)
    return [part for step in _split(text) for part in COMPOUNDS.get(strip_aios(step.lower()), (step,))]


def _split(text: str) -> list[str]:
    if is_step(text) and not _is_search(text):
        # One command already, such as "download the app and open git". A search
        # would swallow the words after it, so a search is still split.
        return [text]
    tokens = text.split()
    starts = [index for index in range(1, len(tokens)) if _verb_at(tokens, index)]
    steps: list[str] = []
    begin = 0
    for position, cut in enumerate(starts):
        left = _trim(tokens[begin:cut])
        following = starts[position + 1] if position + 1 < len(starts) else len(tokens)
        right = _trim(tokens[cut:following])
        if not left or not is_step(left) or _unknown_open(left):
            continue
        joined = tokens[cut - 1] in _JOINERS
        if _is_search(left) and not joined and (not _is_fixed(right) or tokens[cut - 1] in _DANGLING):
            continue
        steps.append(left)
        begin = cut
    steps.append(_trim(tokens[begin:]))
    if len(steps) < 2 or not all(is_step(step) and not _unknown_open(step) for step in steps):
        return [text]
    return steps
