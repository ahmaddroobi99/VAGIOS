"""Misheard commands: the known command phrase closest to words that the fixed commands did not understand.

The small speech model trades sounds. "tab" came out as "tap" in the synthetic-voice baseline of 2026-10-30
(voice_os.controls keeps "close this tap"), and "open firefox" as "open fire folks" on 2026-10-28
(voice_os.apps). Before this module, each such mishearing needed its own alias. ``suggest`` compares what was
heard with every phrase Voice OS knows, read when it is first needed, so the phrases of every pack count:
- voice_os.parse.command_phrases, which holds the pack phrases;
- the phrases of scripts/voice_eval.py;
- the planner's command list (voice_os.taskplan.COMMANDS, which holds each pack's commands).

It also compares their parameterized forms, whose numbers, places and names are slots filled from what was
heard, so "play the turd video" is "play the third video". A form comes from the planner's ``<slot>`` notation,
or from trying a phrase: a word is a slot when putting another number, place or name there changes only that
argument of the same command ("volume to seven percent").

How a heard phrase is compared with a known one:
- Each word gets a sound key. The key is a compact Metaphone (L. Philips, "Hanging on the Metaphone",
  Computer Language 7(12), 1990), with the voicing pairs merged (b/p, d/t, g/k, v/f, z/s, j/ch) as
  voice_os.projects.sound_key merges them for names. "town" and "down" are both TN; "tap" and "tab" are both TP.
- Two words cost the edit distance between their keys (Levenshtein, 1966) plus the distance between their
  letters (difflib's Ratcliff/Obershelp ratio). A word that sounds the same costs least.
- Two phrases are aligned word by word with a weighted edit distance (Wagner and Fischer, 1974). Two heard words
  may join into one known word ("fire fox" is "firefox"), one heard word may split into two, and small words
  such as "the" cost less to add or drop. The score is one minus the cost per word.

A phrase is offered only when all of these hold:
- every word that differs sounds like the word it replaces: the keys are equal, or, when three words or more
  were heard, one edit apart for keys of three letters or more, never the vowel a key keeps at its start (a
  syllable more: "door" is not "editor"); a word heard for two known words, or two for one, has the key of the
  pair, and each of the two adds to it ("that" is not "the date": all three are T);
- at least one word was heard exactly, when two or more were heard;
- no other word was added or lost, except one small word;
- the words hold no negation ("do not open firefox" is never "open firefox");
- the phrase is ahead of every other phrase that could be offered and means something else, by a margin.

A suggestion is ``sure`` when exactly one word differs, it has the same sound key, and its letters are close
too (it costs at most SURE_COST: "town" for "down" costs 0.22, "big" for "back" 0.36). What happens next is
decided by ``decide``. The tier comes from voice_os.registry.tier_for on the phrase's plan, never from the
score. A sure suggestion runs without asking only when its plan is tier 0 or 1 and every step is in _UNASKED:
scrolling and moving between tabs, the video and the sound, the size of the window in use, moving between open
menus, and answers read from this computer. Everything else is asked first, whatever its tier: what opens,
launches, focuses, clicks, presses, searches or switches to something by its name (a name new to Voice OS can
sound like a known one: "kaggle" and "google" are both KL), what leaves or reloads a page (typed text may be
lost), closes or removes something (what it ends may not come back as it was), writes a file or the
clipboard, or sends the screen, a page or a file to a model. It is a list of what may run, not of exceptions,
so a capability added later (a new pack's) is asked until it is listed. Approvals, answers, stop words,
installs, sends, refusals and tier 3 or 4 are never offered.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Callable
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from typing import Any

from voice_os.apps import resolve_app
from voice_os.controls import (
    LIST_CONTROLS, LOUDNESS, MEDIA, MENU, PAGE, PLAYING, RECALL, RECENT_DOWNLOADS, RESULTS, SEEK, SYSTEM,
    TEST_RESULTS, VOLUME, WINDOW, WINDOWS, spoken_number,
)
from voice_os.parse import _NOT_IN_MODEL, Command, command_phrases, parse, strip_aios
from voice_os.paths import ROOT
from voice_os.text import normalize

# How long "Did you mean …?" waits for yes or no.
SUGGEST_SECONDS = 20.0
RUN = "run"
ASK = "ask"
# A phrase is offered at this score and this lead over the next phrase that means something else. It may run
# unasked at the higher pair (tier 0 or 1, and on _UNASKED). A single heard word needs SINGLE_SCORE and is
# always asked.
# scripts/voice_eval.py 2 --fuzzy on 2026-11-01: 1 of 11 command misses fixed ("pass" asked as "pause"), none
# wrong; of 144 readings of 36 ordinary sentences, one was asked about ("next mind" as "next menu"), which the
# two-word rule in _eligible now leaves alone. On 2026-11-02, with that rule and _UNASKED: 353 of 364 command
# readings right, 355 with a yes ("pass" asked as "pause" twice), none run unasked, no wrong suggestion, and
# none of the 144 readings of the ordinary sentences corrected.
ASK_SCORE = 0.7
ASK_MARGIN = 0.1
SURE_SCORE = 0.75
SURE_MARGIN = 0.2
SINGLE_SCORE = 0.75
# A word that differs must cost no more than this, besides sounding alike.
SUB_MAX = 0.5
# The one word of a sure suggestion costs no more than this: "tap" for "tab" (0.25) runs, "top" (0.35) is asked.
SURE_COST = 0.3
# Words cost this much to add or drop, a small word less; a heard word for two known ones (or two for one) adds JOIN.
INDEL = 1.0
INDEL_SMALL = 0.4
JOIN = 0.05
MAX_WORDS = 12
# The most heard words a name slot takes ("open the <name> folder on my desktop").
NAME_WORDS = 6

NUM = "<n>"
ORD = "<ord>"
NAME = "<name>"
_SLOTS = frozenset({NUM, ORD, NAME})
ORDINAL_WORDS = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "last")
NUMBER_WORDS = (
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
    "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty", "thirty", "forty",
    "fifty", "sixty", "seventy", "eighty", "ninety", "hundred",
)
# What a form's slots are tried with when it is checked.
_PROBES = {NAME: "zebra", NUM: "seven", ORD: "third"}
_SMALL = frozenset({"a", "an", "the", "please", "to", "of", "uh", "um", "oh", "so", "just", "now"})
_NEGATIONS = frozenset({"not", "never", "dont", "don't", "no", "nothing", "without"})
# Never offered: only the person approves, answers or stops, and installing, sending or submitting is never
# guessed. The name itself is not a command.
_NEVER_FIRST = frozenset({"approve", "reject", "yes", "no", "download", "install", "submit", "send"})
# Every stop word of the actor (voice_os.ptt _STOP and _STOP_WRITING; tests/test_fuzzy.py keeps them in step).
_NEVER = frozenset({"stop", "cancel", "cancel everything", "stop listening", "stop writing", "stop dictation",
                    "stop dictating", "done writing", "stop everything", "stop what you're doing",
                    "stop what you are doing"})
# The computer's shutdown, restart and log out (voice_os.power) are never a guess at misheard words either.
_NEVER_NAMES = frozenset({"download_extension", "finish_install", "power_off"})
# What a sure suggestion may run without asking (see the module docstring): each capability, with the only
# values one of its arguments may take when not all may. "back", "forward", "reload" and "close_tab" leave
# the page, and a window or menu named is a name.
_UNASKED: dict[str, tuple[str, frozenset[str]] | None] = {
    PAGE: ("action", frozenset({"down", "up", "top", "bottom", "new_tab", "reopen_tab", "next_tab", "previous_tab"})),
    MEDIA: None,
    SEEK: None,
    VOLUME: None,
    WINDOW: ("window", frozenset({"this"})),
    MENU: ("action", frozenset({"next", "previous", "close"})),
    PLAYING: None,
    LOUDNESS: None,
    RESULTS: None,
    WINDOWS: None,
    LIST_CONTROLS: None,
    SYSTEM: None,
    TEST_RESULTS: None,
    RECENT_DOWNLOADS: None,
    RECALL: None,
    # voice_os.desktopitems: the names of the folders on the desktop.
    "list_desktop": None,
}
_VOWELS = frozenset("aeiou")
_LETTERS = {"b": "P", "f": "F", "j": "X", "l": "L", "m": "M", "n": "N", "q": "K", "r": "R", "v": "F", "x": "KS", "z": "S"}


@dataclass(frozen=True)
class Suggestion:
    phrase: str
    heard: str
    score: float
    margin: float
    # Heard words that are not exactly the known word they stand for.
    changed: int
    # Every changed word has the same sound key as its known word.
    same_sound: bool
    # The phrase came from a form whose slots were filled from what was heard.
    filled: bool = False
    # The alignment's cost: for one changed word, what that word costs.
    cost: float = 0.0

    @property
    def sure(self) -> bool:
        """One word off, by sound and nearly by letters, and far ahead of every other meaning."""
        return (self.changed == 1 and self.same_sound and len(self.heard.split()) >= 2 and self.cost <= SURE_COST
                and self.score >= SURE_SCORE and self.margin >= SURE_MARGIN)


@dataclass(frozen=True)
class Known:
    """A phrase Voice OS knows, or a form with slots. ``meaning`` is None for a form: it depends on the slots."""

    words: tuple[str, ...]
    phrase: str
    capability: str
    meaning: tuple[object, ...] | None


@lru_cache(maxsize=8192)
def sound(word: str) -> str:
    """The word's sound key: a compact Metaphone (Philips 1990) with voicing pairs merged. "town" → TN, "tab" → TP."""
    letters = re.sub(r"[^a-z]", "", word.casefold())
    if not letters:
        return ""
    for start, instead in (("kn", "n"), ("gn", "n"), ("pn", "n"), ("wr", "r"), ("ae", "e"), ("wh", "w"), ("x", "s")):
        if letters.startswith(start):
            letters = instead + letters[len(start):]
            break
    if letters.endswith("mb"):
        letters = letters[:-1]
    out: list[str] = []
    index = 0
    while index < len(letters):
        char = letters[index]
        before = letters[index - 1] if index else ""
        after = letters[index + 1] if index + 1 < len(letters) else ""
        later = letters[index + 2] if index + 2 < len(letters) else ""
        step = 1
        if char == before and char != "c":
            code = ""
        elif char in _VOWELS:
            code = "A" if index == 0 else ""
        elif char == "c":
            if after == "h":
                # "school" is K; "chat" is X, as "jet".
                code, step = ("K" if before == "s" else "X"), 2
            elif after == "i" and later == "a":
                code = "X"
            elif after in {"i", "e", "y"}:
                code = "" if before == "s" else "S"
            else:
                code = "K"
        elif char == "d":
            code = "X" if after == "g" and later in {"i", "e", "y"} else "T"
        elif char == "g":
            if after == "h":
                # "ghost", "laugh", "night".
                code, step = ("K" if index == 0 else "F" if index + 2 == len(letters) else ""), 2
            elif after == "n" and (index + 2 == len(letters) or letters[index + 2:] == "ed"):
                code = ""
            else:
                code = "X" if after in {"i", "e", "y"} else "K"
        elif char == "h":
            code = "H" if after in _VOWELS and before not in _VOWELS else ""
        elif char == "k":
            code = "" if before == "c" else "K"
        elif char == "p":
            code, step = ("F", 2) if after == "h" else ("P", 1)
        elif char == "s":
            if after == "h":
                code, step = "X", 2
            else:
                code = "X" if after == "i" and later in {"o", "a"} else "S"
        elif char == "t":
            if after == "h":
                # "three" sounds as "tree" to the small model; the two keys are merged.
                code, step = "T", 2
            elif after == "i" and later in {"o", "a"}:
                code = "X"
            else:
                code = "" if after == "c" and later == "h" else "T"
        elif char in {"w", "y"}:
            code = char.upper() if after in _VOWELS else ""
        else:
            code = _LETTERS.get(char, "")
        out.append(code)
        index += step
    return re.sub(r"(.)\1+", r"\1", "".join(out))


def _distance(left: str, right: str) -> int:
    row = list(range(len(right) + 1))
    for i, a in enumerate(left, 1):
        previous, row[0] = row[0], i
        for j, b in enumerate(right, 1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (a != b))
    return row[-1]


@lru_cache(maxsize=65536)
def word_cost(heard: str, known: str) -> float:
    """0 for the same word; small for a word that sounds the same ("town" for "down", 0.22); 1 for unrelated words."""
    if heard == known:
        return 0.0
    a, b = sound(heard), sound(known)
    keys = _distance(a, b) / max(len(a), len(b), 1)
    letters = 1.0 - SequenceMatcher(None, heard, known).ratio()
    return min(1.0, 0.15 + 0.85 * (0.65 * keys + 0.35 * letters))


@lru_cache(maxsize=65536)
def alike(heard: str, known: str) -> bool:
    """The two words sound alike: the same key, or one edit apart when the keys are three letters or longer.

    The key keeps a vowel only at the start of a word (A), where it is a syllable of its own: a key that has it
    where the other does not is a word with a syllable more, not a sound heard wrong. "editor" (ATR) is not
    "door" (TR), "open" (APN) is not "pen" (PN) or "reopen" (RPN), while "cause" (KS) is "close" (KLS) with a
    consonant lost and "west" (WST) is "list" (LST) with one heard wrong.
    """
    a, b = sound(heard), sound(known)
    gap = _distance(a, b)
    if gap == 0:
        return word_cost(heard, known) <= SUB_MAX
    return (gap == 1 and max(len(a), len(b)) >= 3 and a.startswith("A") == b.startswith("A")
            and word_cost(heard, known) <= SUB_MAX)


def _tokens(text: str) -> list[str]:
    return re.sub(r"[^a-z0-9' ]", " ", normalize(text)).split()


def _number(words: list[str]) -> bool:
    if not words or words[0] == "and" or words[-1] == "and":
        return False
    if not all(word in NUMBER_WORDS or word.isdigit() or word == "and" for word in words):
        return False
    return spoken_number(" ".join(words)) is not None


def _meaning(command: Command, phrase: str) -> tuple[object, ...]:
    """What a phrase does: the command and its arguments. Phrases the actor answers itself mean themselves."""
    if command.kind not in {"action", "control"} or not command.name:
        return ("phrase", phrase)
    target = command.target
    if command.name == "open_app":
        app = resolve_app(target)
        target = app.key if app is not None else target
    extra = tuple(sorted((key, str(value)) for key, value in command.extra.items()))
    return (command.name, target, command.query, extra)


def _never_offered(words: tuple[str, ...]) -> bool:
    """Answers, stop words, installs and sends; the name; words the model lacks; and a grammar lead-in that a
    topic follows ("search the web for"), which is no command by itself."""
    phrase = " ".join(words)
    return (not words or phrase in _NEVER or words[0] in _NEVER_FIRST or words[-1] == "for" or "aios" in words
            or "a i o s" in phrase or not _NOT_IN_MODEL.isdisjoint(words))


def _eval_phrases(path: Path | None = None) -> list[str]:
    """The phrases scripts/voice_eval.py speaks (its COMMANDS and SEARCHES), read without running the script."""
    try:
        tree = ast.parse((path or ROOT / "scripts" / "voice_eval.py").read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError):
        return []
    found: list[str] = []
    for node in tree.body:
        if not (isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
                and node.target.id in {"COMMANDS", "SEARCHES"} and node.value is not None):
            continue
        try:
            items = ast.literal_eval(node.value)
        except ValueError:
            continue
        for item in items:
            if isinstance(item, tuple) and item and isinstance(item[0], str):
                found.append(" ".join(_tokens(strip_aios(" ".join(_tokens(item[0]))))))
    return found


def _planner_phrases() -> list[str]:
    """The planner's command list as phrases, its <slots> kept: "find my <name> repository", "open the <ord> result".

    Remarks in brackets are dropped and a choice such as <home|documents|desktop> gives one phrase per choice.
    """
    from voice_os.taskplan import COMMANDS

    found: list[str] = []
    for item in COMMANDS.split(" | "):
        text = " ".join(re.sub(r"\([^)]*\)", " ", item).split()).casefold()
        choice = re.search(r"<([a-z ]+(?:\|[a-z ]+)+)>", text)
        options = [text[:choice.start()] + option + text[choice.end():] for option in choice.group(1).split("|")] \
            if choice else [text]
        for option in options:
            option = re.sub(r"<first\.\.tenth>", f" {ORD} ", option)
            option = re.sub(r"<number>", f" {NUM} ", option)
            found.append(" ".join(re.sub(r"<[^>]*>", f" {NAME} ", option).split()))
    return found


def _probe(words: list[str] | tuple[str, ...], start: int, length: int, value: str) -> str:
    return " ".join([*words[:start], value, *words[start + length:]])


def _is_slot(trial: str, probe: str, command: Command, phrase: str) -> bool:
    """True when ``trial`` (the phrase with ``probe`` in one place) is the same command with other arguments."""
    tried = parse(trial)
    if tried.name != command.name or _meaning(tried, trial) == _meaning(command, phrase):
        return False
    if probe == _PROBES[NAME]:
        # A name slot: the probe word must come back as an argument.
        return probe in {tried.query, tried.target, *(str(value) for value in tried.extra.values())}
    return True


def _find(words: list[str], wanted: list[str]) -> int | None:
    for start in range(len(words) - len(wanted) + 1):
        if words[start:start + len(wanted)] == wanted:
            return start
    return None


def _framed(tokens: list[str] | tuple[str, ...]) -> bool:
    """Two frame words at least, not counting small ones, and one name slot at most, so a slot is never most of
    the phrase: "click <name>" or "return to <name>" would take almost anything."""
    return sum(1 for token in tokens if token not in _SLOTS and token not in _SMALL) >= 2 and list(tokens).count(NAME) <= 1


def _form(phrase: str, command: Command) -> tuple[str, ...] | None:
    """The phrase with its numbers, places and names as slots, or None when it has none ("scroll down")."""
    if command.kind not in {"action", "control"} or not command.name:
        return None
    words = phrase.split()
    slots: dict[int, tuple[int, str]] = {}
    for index, word in enumerate(words):
        if word in ORDINAL_WORDS:
            probe = "fifth" if word != "fifth" else "third"
            if _is_slot(_probe(words, index, 1, probe), probe, command, phrase):
                slots[index] = (1, ORD)
    index = 0
    while index < len(words):
        end = index
        while end < len(words) and (words[end] in NUMBER_WORDS or (
                words[end] == "and" and end > index and end + 1 < len(words) and words[end + 1] in NUMBER_WORDS)):
            end += 1
        if end > index:
            probe = "eight" if words[index:end] == ["seven"] else "seven"
            if _is_slot(_probe(words, index, end - index, probe), probe, command, phrase):
                slots[index] = (end - index, NUM)
            index = end
        else:
            index += 1
    for value in [command.query, *(str(value) for value in command.extra.values())]:
        wanted = value.split()
        start = _find(words, wanted) if wanted else None
        if start is None or any(start < taken + size and taken < start + len(wanted)
                                for taken, (size, _slot) in slots.items()):
            continue
        if _is_slot(_probe(words, start, len(wanted), _PROBES[NAME]), _PROBES[NAME], command, phrase):
            slots[start] = (len(wanted), NAME)
    if not slots:
        return None
    tokens: list[str] = []
    index = 0
    while index < len(words):
        size, slot = slots.get(index, (1, words[index]))
        tokens.append(slot)
        index += size
    return tuple(tokens) if _framed(tokens) else None


def _checked_form(tokens: tuple[str, ...]) -> str:
    """The command a planner form names when its slots are tried, or "" when it names none."""
    trial = " ".join(_PROBES.get(token, token) for token in tokens)
    command = parse(trial)
    if command.kind not in {"action", "control"} or not command.name or not _framed(tokens):
        return ""
    if NAME in tokens and _PROBES[NAME] not in {command.query, command.target,
                                                *(str(value) for value in command.extra.values())}:
        return ""
    return command.name


@lru_cache(maxsize=1)
def universe() -> tuple[Known, ...]:
    """Every phrase that may be offered, and the forms with slots of those that have numbers, places or names.

    A phrase whose number or place is a slot is offered only as its form, so "volume to fifty percent" does not
    compete with "volume to forty percent" when "forty" was heard.
    """
    found: dict[tuple[str, ...], Known] = {}
    for spoken in dict.fromkeys([*command_phrases(), *_eval_phrases(), *_planner_phrases()]):
        words = tuple(_tokens(spoken)) if NAME not in spoken and NUM not in spoken and ORD not in spoken \
            else tuple(spoken.split())
        if _never_offered(words):
            continue
        if _SLOTS.intersection(words):
            capability = _checked_form(words)
            if capability and capability not in _NEVER_NAMES:
                found.setdefault(words, Known(words, spoken, capability, None))
            continue
        phrase = " ".join(words)
        command = parse(phrase)
        if command.kind == "refuse" or command.name in _NEVER_NAMES:
            continue
        form = _form(phrase, command)
        if form is not None:
            found.setdefault(form, Known(form, phrase, command.name, None))
        if form is None or NAME in form and NUM not in form and ORD not in form:
            found.setdefault(words, Known(words, phrase, command.name, _meaning(command, phrase)))
    return tuple(found.values())


@lru_cache(maxsize=1)
def _index() -> dict[str, tuple[Known, ...]]:
    """Known phrases and forms by each of their words, and one-word phrases under ""."""
    lists: dict[str, list[Known]] = {}
    for known in universe():
        for word in set(known.words) - _SLOTS:
            lists.setdefault(word, []).append(known)
        if len(known.words) == 1:
            lists.setdefault("", []).append(known)
    return {word: tuple(items) for word, items in lists.items()}


@lru_cache(maxsize=1)
def _known_texts() -> frozenset[str]:
    """Phrases heard exactly as known: nothing to correct, offered or not ("yes", "stop")."""
    return frozenset({" ".join(_tokens(phrase)) for phrase in [*command_phrases(), *_eval_phrases()]}
                     | {known.phrase for known in universe() if known.meaning is not None})


# An alignment so far: cost, changed words, all alike, all the same sound, small words added or dropped,
# other words added or dropped, known words heard exactly, slot fills in order.
_Cell = tuple[float, int, bool, bool, int, int, int, tuple[str, ...]]


def _slot_cost(slot: str, heard: list[str]) -> tuple[float, bool, bool, str] | None:
    """Heard words in a slot: cost, alike, same sound, and the words that fill it."""
    if slot == NAME:
        return (0.0, True, True, " ".join(heard)) if 1 <= len(heard) <= NAME_WORDS else None
    if slot == NUM and _number(heard):
        return 0.0, True, True, " ".join(heard)
    if len(heard) != 1:
        return None
    word = heard[0]
    if slot == ORD and word in ORDINAL_WORDS:
        return 0.0, True, True, word
    choices = ORDINAL_WORDS if slot == ORD else NUMBER_WORDS
    best = min(choices, key=lambda choice: word_cost(word, choice))
    return word_cost(word, best), alike(word, best), sound(word) == sound(best), best


def _step(cell: _Cell | None, cost: float, *, changed: int = 0, alike_: bool = True, same: bool = True,
          small: int = 0, lost: int = 0, exact: int = 0, fill: str | None = None) -> _Cell | None:
    if cell is None:
        return None
    total, was_changed, was_alike, was_same, was_small, was_lost, was_exact, fills = cell
    return (total + cost, was_changed + changed, was_alike and alike_, was_same and same, was_small + small,
            was_lost + lost, was_exact + exact, fills if fill is None else (*fills, fill))


def _better(left: _Cell | None, right: _Cell | None) -> _Cell | None:
    if left is None:
        return right
    if right is None:
        return left
    return right if (right[0], right[1]) < (left[0], left[1]) else left


@lru_cache(maxsize=65536)
def _both_heard(left: str, right: str) -> bool:
    """Each of two words adds to the sound key of the pair they make.

    The key drops vowels and merges a repeated sound: "the date" is T, as "the" and "date" each are, and "meta
    ai" is MT, as "meta" is. "fire fox" (FRFKS) holds both FR and FKS.
    """
    pair = sound(left + right)
    return len(pair) > max(len(sound(left)), len(sound(right)))


def _replace(cell: _Cell | None, heard: str, known: str, join: float = 0.0, both: bool = True) -> _Cell | None:
    """One heard word for one known word; with ``join``, two heard words run together, or one known word pair.

    A join keeps the sound exactly ("fire fox" is "firefox", "desk top" is "desktop"): a word boundary heard
    in the wrong place and a sound heard wrong are two mistakes, and "open calculator" is not "open google
    calendar". Each of the two words must add to that sound (``both``, from _both_heard): one that adds nothing
    was not heard at all, so "what is that" is not "what is the date" though "that" and "the date" are both T.
    Such a join stays the cheapest alignment it is, but is not alike, so the phrase is not offered.
    """
    cost = word_cost(heard, known)
    same = sound(heard) == sound(known)
    like = (same and both and cost <= SUB_MAX) if join else alike(heard, known)
    return _step(cell, join + cost, changed=int(cost > 0 or join > 0), alike_=like, same=same,
                 exact=int(cost == 0 and join == 0))


def _align(heard: list[str], known: tuple[str, ...]) -> _Cell | None:
    """The cheapest word alignment of the heard words with a known phrase or form (weighted edit distance)."""
    rows, cols = len(heard), len(known)
    table: list[list[_Cell | None]] = [[None] * (cols + 1) for _ in range(rows + 1)]
    table[0][0] = (0.0, 0, True, True, 0, 0, 0, ())
    for i in range(rows + 1):
        for j in range(cols + 1):
            best = table[i][j]
            target = known[j - 1] if j else ""
            if i and j and target in _SLOTS:
                for size in range(1, min(i, NAME_WORDS if target == NAME else 3) + 1):
                    taken = _slot_cost(target, heard[i - size:i])
                    if taken is not None:
                        cost, like, same, fill = taken
                        best = _better(best, _step(table[i - size][j - 1], cost, changed=int(cost > 0),
                                                   alike_=like, same=same, fill=fill))
            elif i and j:
                best = _better(best, _replace(table[i - 1][j - 1], heard[i - 1], target))
                if i >= 2:
                    best = _better(best, _replace(table[i - 2][j - 1], heard[i - 2] + heard[i - 1], target, JOIN,
                                                  _both_heard(heard[i - 2], heard[i - 1])))
                if j >= 2 and known[j - 2] not in _SLOTS:
                    best = _better(best, _replace(table[i - 1][j - 2], heard[i - 1], known[j - 2] + target, JOIN,
                                                  _both_heard(known[j - 2], target)))
            if i:
                little = heard[i - 1] in _SMALL
                best = _better(best, _step(table[i - 1][j], INDEL_SMALL if little else INDEL, changed=1,
                                           small=int(little), lost=int(not little)))
            if j and target not in _SLOTS:
                little = target in _SMALL
                best = _better(best, _step(table[i][j - 1], INDEL_SMALL if little else INDEL, changed=1,
                                           small=int(little), lost=int(not little)))
            table[i][j] = best
    return table[rows][cols]


def _eligible(cell: _Cell, heard: list[str], known: Known) -> bool:
    _cost, changed, like, same, small, lost, exact, _fills = cell
    if changed == 0 or not like or lost or small > 1:
        return False
    if len(heard) <= 2 and not same:
        # One or two words are too easily other words: what differs must have the same sound key. With a key
        # one letter off, "never mind" heard as "next mind" became "next menu" (scripts/voice_eval.py, 2026-11-01).
        return False
    if len(heard) == 1:
        # One word alone: only a single known word.
        return len(known.words) == 1
    return exact >= 1 and changed <= min(2, max(1, len(heard) // 2))


def _filled(known: Known, fills: tuple[str, ...]) -> str:
    values = iter(fills)
    return " ".join(next(values, token) if token in _SLOTS else token for token in known.words)


def _meaning_of(known: Known, phrase: str) -> tuple[object, ...] | None:
    """The meaning of a phrase from a form once its slots are filled; None when it no longer names that command."""
    if known.meaning is not None:
        return known.meaning
    command = parse(phrase)
    if command.name != known.capability:
        return None
    return _meaning(command, phrase)


def suggest(heard: str) -> Suggestion | None:
    """The known command phrase the heard words most likely were, or None when none is close and clearly ahead."""
    words = _tokens(heard)
    if not words or len(words) > MAX_WORDS or _NEGATIONS.intersection(words):
        return None
    text = " ".join(words)
    if text in _known_texts():
        return None
    index = _index()
    pool = index.get("", ()) if len(words) == 1 else {known: None for word in words for known in index.get(word, ())}
    ranked: list[tuple[float, str, tuple[object, ...], _Cell, Known]] = []
    for known in pool:
        if NAME not in known.words and abs(len(known.words) - len(words)) > 3:
            continue
        cell = _align(words, known.words)
        if cell is None or not _eligible(cell, words, known):
            continue
        phrase = _filled(known, cell[7])
        meaning = _meaning_of(known, phrase)
        if meaning is not None and phrase != text:
            ranked.append((1.0 - cell[0] / max(len(words), len(known.words)), phrase, meaning, cell, known))
    if not ranked:
        return None
    ranked.sort(key=lambda item: (-item[0], item[1]))
    score, phrase, meaning, cell, known = ranked[0]
    rival = next((other[0] for other in ranked[1:] if other[2] != meaning), 0.0)
    if score < (SINGLE_SCORE if len(words) == 1 else ASK_SCORE) or score - rival < ASK_MARGIN:
        return None
    return Suggestion(phrase, text, round(score, 3), round(score - rival, 3), cell[1], cell[3],
                      filled=known.meaning is None, cost=round(cell[0], 3))


def unasked(capability: str, arguments: dict[str, str]) -> bool:
    """The step may run on a sure suggestion without a question: its capability and arguments are in _UNASKED."""
    if capability not in _UNASKED:
        return False
    only = _UNASKED[capability]
    return only is None or str(arguments.get(only[0], "")) in only[1]


def decide(found: Suggestion, planner: Callable[[str], Any], capabilities: dict[str, Any]) -> str:
    """RUN, ASK or "" (say nothing new). The tier is the phrase's plan through voice_os.registry.tier_for.

    The actor's own phrases ("pause", "what can i say") have no plan and no registry tier: they are asked,
    never run unasked. A filled form with no plan, or an open with no plan ("I cannot open that."), names
    nothing that runs. A plan that is a refusal or a question back, an unknown capability, and tier 3 or 4 are
    never offered. Only a sure suggestion whose plan is tier 0 or 1, every step in _UNASKED, runs unasked.
    """
    from voice_os.registry import tier_for

    planned = planner(found.phrase)
    if isinstance(planned, str):
        return ""
    if planned is None:
        return "" if found.filled or parse(found.phrase).name == "open_app" else ASK
    if any(step.capability in _NEVER_NAMES for step in planned.steps):
        return ""  # the computer's power and an install's own steps are never a guess
    tiers = [tier_for(step.capability, step.arguments, capabilities) for step in planned.steps]
    known = [tier for tier in tiers if tier is not None]
    if not known or len(known) != len(tiers) or max(known) >= 3:
        return ""
    quiet = all(unasked(step.capability, step.arguments) for step in planned.steps)
    return RUN if found.sure and max(known) <= 1 and quiet else ASK
