"""Numbers on what can be clicked: "show numbers", then "click twelve"; "hide numbers" takes them away.

As macOS Voice Control's "show numbers" does, but from the screen's words. The window in use is read with OCR
(voice_os.screen.Screen.control_words: the doubled, sparse-text pass that voice_os.clicks reads buttons with;
the screenshot is deleted as soon as it is read), its words are grouped into labels, and each label gets a number,
top to bottom and then left to right. The numbers are drawn as badges over the window (voice_os.orb.HintOverlay,
click-through and never focused); without that window, as in the command line, they are said with their labels.
"click twelve" then clicks the middle of label twelve in that window, as "click save" does. "click number five"
picks the fifth search result when no numbers are showing, as it always has (voice_os.controls._pick); while numbers
are showing on the window in use it means number five (claim, through voice_os.packs.Pack.claim).

Labels. Words on one row of the window that sit closer than 0.6 of a word's height belong to one control, the rule
voice_os.clicks.control_text uses ("Save and Send" is one button; "File  Edit" are two menus). A run of up to four
words is a label; a longer run is a line of text, numbered by its first four words only after every shorter label
has a number, so menus, buttons, tabs and links come before paragraphs. At most 60 numbers. Rows are found from
the words' positions, not from Tesseract's line numbers, so a control is never split by how OCR grouped it. A row
that may hold a secret ("password: …", a key's shape; voice_os.files._withhold) gets no number at all.

Safety. The tier of "click twelve" comes from the label's own words (voice_os.clicks.tier_for_label): a label that
sends, pays, deletes, installs, publishes or downloads waits for "approve submit", and so does one whose words
together do ("save file", "add to firefox"). The number is bound to its label, the place
that label was read and its window before the tier is computed and anything is asked (Runtime._bind and
PackCapability.bind), so an approval covers that control and nothing that appears later, even when the numbers
are shown again while the approval waits; a longer run keeps such words and phrases after its first four ("yes i
understand permanently … delete", "click here to save … save file"), so its tier sees them, and a label that only
agrees ("OK", "Yes") carries such words of the window it is in ("ok … delete", "ok … save file"), so a confirmation
pressed by number waits for "approve submit" as the button that says delete would. Numbers expire when the window in use, its title (without the marks
that come and go, dictation.plain_title) or its size changes, and when the drawn numbers left the screen because
another window came to the front or this one moved. Before the click the window is read again and the
label must still be where it was, because scrolling moves labels without changing the title; otherwise nothing is
clicked. A click counts only when something visible changed (voice_os.visualcheck); one that changed nothing, or
after which its window was no longer shown, is reported as unconfirmed and never repeated. The numbers go away after a click. Terminals are never numbered or
clicked, nothing is typed, and Enter is never pressed.

Nothing is numbered or clicked while the program has a menu or list open (desktop.popups): a menu is a window of
its own over this one, which a picture of this window does not show, so a click at a number's place would land on
the menu item there instead. A page that is a robot check (voice_os.pagecontrol.robot_check) or shows a robot check's
picture puzzle ("Select all images with …", robot_page) is not numbered, a puzzle that opened after the numbers
stops the click, and a control that asks you to prove you are human ("I'm not a robot") never gets a number: robot
checks are not answered (AGENTS.md).
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any

from voice_os import clicks
from voice_os.clicks import AGREE, CHOOSER_REFUSAL, CONTEXT_WORDS, IN_DIALOG, ClickTarget, browser_file_chooser, confirm_label, in_order, consequential, tier_for_label
from voice_os.dictation import plain_title, window_in_use
from voice_os.packs import Match, Pack, PackCapability
from voice_os.pagecontrol import robot_check
from voice_os.screen import Word
from voice_os.visualcheck import CHANGED, GONE, take, wait_for_change

MAX_HINTS = 60
MAX_WORDS = 4
# ctx.notes keys: the numbers shown, and what the last click by number changed.
NOTE = "hints"
CLICKED = "hint_click"
# A label of one character counts only when OCR is this sure of it (a page number "2"); else it is an icon's noise.
SURE = 85.0
# Before the click a label may have moved this many pixels and still be the same label.
MOVED = 6
UNBOUND = "-"
# What "click twelve" names before it is bound to what number twelve showed (bind_click_hint).
BOUND = ("label", "window", "place")
_NUMBER = re.compile(r"[0-9]{1,2}")
# Words of a control that asks you to prove you are human: reCAPTCHA's "I'm not a robot", hCaptcha's "I am human",
# Cloudflare's "Verify you are human". Such a control gets no number.
_ROBOT_WORDS = re.compile(r"\b(?:not a robot|i am human|i m human|you are human|are you a robot|are you human|"
                          r"(?:re|h)?captcha)\b")
# The prompts of a robot check's picture puzzle (reCAPTCHA, hCaptcha). pagecontrol.robot_check knows the pages that
# ask you to wait or to tick a box; a puzzle asks you to pick, and its Verify, Skip and choices would answer it.
_PUZZLE = re.compile(r"\b(?:select all (?:the )?(?:images|squares|pictures)|click verify once there are none left|"
                     r"if there are none click skip|click (?:on )?(?:each|every|all) (?:image|picture)s?|"
                     r"verify you are a human)\b")
# Labels that only agree to what the window around them asks ("Delete this repository?  Cancel  OK"), and how many
# of the window's consequential words a confirming label carries: voice_os.clicks.AGREE and CONTEXT_WORDS.
_AGREE = AGREE
_CONTEXT_WORDS = CONTEXT_WORDS
_ONES = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19,
}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60}


@dataclass(frozen=True)
class Label:
    """A clickable label: its spoken words, and the box of those words in the window's picture."""

    text: str
    left: int
    top: int
    width: int
    height: int
    # Part of a line of text longer than MAX_WORDS words.
    long: bool = False

    @property
    def centre(self) -> tuple[int, int]:
        return self.left + self.width // 2, self.top + self.height // 2


@dataclass(frozen=True)
class Hint:
    number: int
    label: Label


@dataclass
class Shown:
    """The numbers on one window: what "click <number>" may click, and what makes them out of date."""

    wid: int
    title: str
    app: str
    geometry: tuple[int, int, int, int]
    hints: list[Hint] = field(default_factory=list)
    drawn: bool = False
    # Consequential words and phrases read anywhere in the window when it was numbered (_risky), for _binding; in a
    # dialog its title's too.
    risky: tuple[str, ...] = ()
    # The window is a dialog: a confirming label in it ("Continue", "Next") does what the dialog asks.
    dialog: bool = False

    def hint(self, number: int) -> Hint | None:
        return self.hints[number - 1] if 1 <= number <= len(self.hints) else None


def _spoken(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.casefold())


def _risky(tokens: list[str]) -> list[str]:
    """The words and phrases of ``tokens`` that make a click consequential (voice_os.clicks.consequential), in the
    order they first come: phrases of several words too ("save file", "add to firefox"), which no word of theirs
    makes consequential alone."""
    return in_order(tokens)


def rows(words: list[Word], spoken: bool = True) -> list[list[Word]]:
    """Readable words grouped by the row they sit on (their middles within half a word's height), top to bottom.

    With ``spoken`` False, marks with no letters or digits (":", "=") are kept, for the secret check in labels().
    """
    found: list[list[Word]] = []
    for word in sorted(words, key=lambda item: (item.top + item.height / 2, item.left)):
        if word.conf < clicks._MIN_CONFIDENCE or (spoken and not _spoken(word.text)):
            continue
        middle = word.top + word.height / 2
        if found:
            first = found[-1][0]
            if abs(middle - (first.top + first.height / 2)) <= max(first.height, word.height) / 2:
                found[-1].append(word)
                continue
        found.append([word])
    return found


def runs(words: list[Word]) -> list[list[Word]]:
    """Each row cut where a gap wider than a control's spacing separates two words: one run, one control."""
    found: list[list[Word]] = []
    for row in rows(words):
        ordered = sorted(row, key=lambda item: item.left)
        run = [ordered[0]]
        for word in ordered[1:]:
            last = run[-1]
            if word.left - (last.left + last.width) <= clicks._SAME_LABEL_GAP * max(last.height, word.height):
                run.append(word)
            else:
                found.append(run)
                run = [word]
        found.append(run)
    return found


def label_of(run: list[Word]) -> Label | None:
    """The label of one run: its first MAX_WORDS words, plus any consequential word of the rest; None for noise and
    for a control that asks you to prove you are human."""
    parts = [(word, _spoken(word.text)) for word in run]
    if _ROBOT_WORDS.search(" ".join(token for _word, tokens in parts for token in tokens)):
        return None
    head = parts[:MAX_WORDS]
    text = " ".join(token for _word, tokens in head for token in tokens)
    if len(text.replace(" ", "")) < 2 and min(word.conf for word, _tokens in head) < SURE:
        return None
    rest = [token for _word, tokens in parts[MAX_WORDS:] for token in tokens]
    risky = list(dict.fromkeys(token for token in rest if consequential([token])))
    # A phrase of several words that the cut after MAX_WORDS parts ("click here to save | file") or that the rest holds.
    kept = text.split()
    risky += [phrase for phrase in _risky(kept + rest) if " " in phrase and phrase not in consequential(kept)]
    if risky:
        text = f"{text} … {' '.join(risky)}"
    left = min(word.left for word, _tokens in head)
    top = min(word.top for word, _tokens in head)
    right = max(word.left + word.width for word, _tokens in head)
    bottom = max(word.top + word.height for word, _tokens in head)
    return Label(text, left, top, right - left, bottom - top, long=len(parts) > MAX_WORDS)


def readable_runs(words: list[Word]) -> list[list[Word]]:
    """The runs of a window's words (runs), without any row that may hold a secret ("password: …", "api_key = …", the
    shape of a key; files._withhold): the whole row, because a gap may part the name from its value. Such words are
    never said, shown in an approval or written to the audit log (labels, voice_os.perception)."""
    from voice_os.files import _withhold

    kept = [
        word
        for row in rows(words, spoken=False)
        if not _withhold(" ".join(item.text for item in sorted(row, key=lambda item: item.left)))[1]
        for word in row
    ]
    return runs(kept)


def labels(words: list[Word]) -> list[Label]:
    """The labels of a window's words. A row that may hold a secret gets no label at all (readable_runs)."""
    found = [label_of(run) for run in readable_runs(words)]
    return [label for label in found if label is not None]


def page_text(words: list[Word]) -> str:
    """The window's readable words in reading order, for the robot-check test (pagecontrol.robot_check)."""
    return " ".join(word.text for row in rows(words) for word in sorted(row, key=lambda item: item.left))


def robot_page(title: str, words: list[Word]) -> bool:
    """The window shows a robot check: a page pagecontrol.robot_check knows, or a picture puzzle open on it."""
    text = page_text(words)
    return robot_check(title, text) or _PUZZLE.search(" ".join(_spoken(text))) is not None


def reading_order(items: list[Label]) -> list[Label]:
    """Top to bottom, then left to right: labels whose middles are within half a height share a row."""
    lines: list[list[Label]] = []
    for item in sorted(items, key=lambda label: (label.top + label.height / 2, label.left)):
        middle = item.top + item.height / 2
        if lines:
            first = lines[-1][0]
            if abs(middle - (first.top + first.height / 2)) <= max(first.height, item.height) / 2:
                lines[-1].append(item)
                continue
        lines.append([item])
    return [label for line in lines for label in sorted(line, key=lambda label: label.left)]


def _overlap(first: Label, second: Label) -> float:
    width = min(first.left + first.width, second.left + second.width) - max(first.left, second.left)
    height = min(first.top + first.height, second.top + second.height) - max(first.top, second.top)
    if width <= 0 or height <= 0:
        return 0.0
    return width * height / max(1, min(first.width * first.height, second.width * second.height))


def number(found: list[Label]) -> list[Hint]:
    """Numbers for at most MAX_HINTS labels: short ones first, then lines of text, all in reading order.

    The same words read twice at the same place count once; the same words at two places are two controls, and
    telling those apart is what the numbers are for.
    """
    unique: list[Label] = []
    for label in found:
        if not any(label.text == kept.text and _overlap(label, kept) > 0.5 for kept in unique):
            unique.append(label)
    short = reading_order([label for label in unique if not label.long])[:MAX_HINTS]
    lines = reading_order([label for label in unique if label.long])[: MAX_HINTS - len(short)]
    return [Hint(index, label) for index, label in enumerate(reading_order(short + lines), 1)]


def spoken_hint(text: str) -> int | None:
    """A hint number from "twelve", "twenty one" or "12"; None outside 1 to MAX_HINTS or for anything else."""
    words = text.split()
    value: int | None = None
    if len(words) == 1 and words[0].isdigit():
        value = int(words[0])
    elif len(words) == 1:
        value = _ONES.get(words[0], _TENS.get(words[0]))
    elif len(words) == 2 and words[0] in _TENS and _ONES.get(words[1], 10) < 10:
        value = _TENS[words[0]] + _ONES[words[1]]
    return value if value is not None and 1 <= value <= MAX_HINTS else None


# "click twelve", "click on 12", "tap twenty one", "click number twenty". "click number two" to "ten" still parse
# as the search results by place (voice_os.controls._pick, tried first); claim() takes them while numbers show.
_CLICK_NUMBER = re.compile(r"^(?:click|tap)(?: on)?(?: the)?(?: number)? (?P<n>[a-z0-9]+(?: [a-z]+)?)$")
_CLAIM_NUMBER = re.compile(r"^(?:click|tap|choose|pick|select)(?: on)?(?: the)? number (?P<n>[a-z0-9]+(?: [a-z]+)?)$")
_SHOW = frozenset({"show numbers", "show the numbers", "show me the numbers", "show hints", "show the hints"})
_HIDE = frozenset({"hide numbers", "hide the numbers", "hide hints", "hide the hints", "clear the numbers",
                   "remove the numbers"})


def hint_number(phrase: str) -> int | None:
    """The number in "click twelve" and its kin, or None when the phrase is not a click by number."""
    found = _CLICK_NUMBER.match(phrase)
    return None if found is None else spoken_hint(found.group("n"))


def _unbound(value: int) -> dict[str, str]:
    return {"number": str(value), **dict.fromkeys(BOUND, UNBOUND)}


def match(phrase: str) -> Match:
    if phrase in _SHOW:
        return "show_hints", {}
    if phrase in _HIDE:
        return "hide_hints", {}
    value = hint_number(phrase)
    if value is not None:
        return "click_hint", _unbound(value)
    return None


def _overlay(ctx: Any) -> Any:
    return getattr(ctx, "overlay", None)


def _gone(ctx: Any, shown: Shown) -> bool:
    """True when the numbers were drawn and are no longer on the screen: the overlay takes them away by itself when
    another window comes to the front or this one moves (voice_os.orb.HintOverlay.follow). A number you can no
    longer see is not clicked."""
    if not shown.drawn:
        return False
    overlay = _overlay(ctx)
    return overlay is None or not overlay.showing()


def claim(phrase: str, ctx: Any) -> tuple[str, dict[str, str]] | None:
    """"click number five" while numbers are showing on the window in use: number five on the screen, not the fifth
    search result that the same words pick at other times (voice_os.packs.Pack.claim, asked by Runtime._claimed)."""
    found = _CLAIM_NUMBER.match(phrase)
    if found is None:
        return None
    value = spoken_hint(found.group("n"))
    shown = ctx.notes.get(NOTE)
    if value is None or not isinstance(shown, Shown):
        return None
    target = window_in_use(ctx.desktop)
    if target is None or target.wid != shown.wid:
        return None
    try:
        gone = _gone(ctx, shown)
    except Exception:
        # The numbers may still be drawn. The phrase is not given its other meaning, another click, on a guess:
        # the click by number checks again before anything is asked (bind_click_hint) and does nothing if it
        # still cannot tell.
        gone = False
    return None if gone else ("click_hint", _unbound(value))


def _menu_problem(desktop: Any, wid: int, app: str, open_says: str) -> str:
    """``open_says`` when the program of ``wid`` has a menu or list open (desktop.popups), a refusal when that cannot
    be read, else "".

    A menu is a window of its own over this one. A picture of this window does not show it, so a number drawn there
    could sit under it, and a click at that number's place would land on the menu item instead.
    """
    try:
        menus = desktop.popups(wid)
    except Exception:
        return f"I could not check {app} for an open menu, so I did nothing."
    return open_says if menus else ""


def forget(ctx: Any) -> None:
    """No numbers any more: neither kept for "click <number>" nor drawn."""
    ctx.notes.pop(NOTE, None)
    overlay = _overlay(ctx)
    if overlay is not None:
        overlay.hide()


def _stale(desktop: Any, shown: Shown) -> str:
    """Why the numbers no longer fit the window in use, or ""."""
    target = window_in_use(desktop)
    if target is None or target.wid != shown.wid:
        return f"The numbers were for {shown.app}, which is no longer the window in use."
    if plain_title(target.title) != plain_title(shown.title):
        return f"The page in {shown.app} changed since the numbers were shown."
    try:
        geometry = tuple(desktop.geometry(shown.wid))
    except Exception:
        return f"I could not check {shown.app}."
    if geometry != shown.geometry:
        return f"{shown.app} moved or changed size since the numbers were shown."
    return ""


def run_show_hints(_arguments: dict[str, str], ctx: Any) -> str:
    forget(ctx)
    target = window_in_use(ctx.desktop)
    if target is None:
        return "I cannot see a window to number."
    if target.kind == "terminal":
        return "I do not number or click things in the terminal."
    if ctx.screen is None:
        return "I cannot read the screen."
    if browser_file_chooser(ctx.desktop, target.wid, target.title):
        return CHOOSER_REFUSAL
    menu = _menu_problem(ctx.desktop, target.wid, target.label,
                         f"{target.label} has a menu open. Close it first, or say click and the words on the menu.")
    if menu:
        return menu
    ctx.cancel.check()
    left, top, width, height = ctx.desktop.geometry(target.wid)
    words = ctx.screen.control_words(target.wid, cancel=ctx.cancel)
    ctx.cancel.check()
    text = page_text(words)
    if robot_page(target.title, words):
        return "This page is a robot check, which I do not answer, so I did not number it."
    hints = number(labels(words))
    if not hints:
        return f"I could not read any words to number in {target.label}."
    try:
        dialog = ctx.desktop.window_kind(target.wid) == "dialog"
    except Exception:
        dialog = False
    risky = tuple(_risky((_spoken(target.title) if dialog else []) + _spoken(text)))[:_CONTEXT_WORDS]
    shown = Shown(target.wid, target.title, target.label, (left, top, width, height), hints, risky=risky,
                  dialog=dialog)
    ctx.notes[NOTE] = shown
    overlay = _overlay(ctx)
    if overlay is not None:
        badges = [(hint.number, hint.label.left, hint.label.top) for hint in hints]
        shown.drawn = bool(overlay.show_hints(shown.geometry, badges, window=target.wid))
    count = f"{len(hints)} number{'s' if len(hints) != 1 else ''}"
    if shown.drawn:
        return f"{count} on {target.label}. Say click and a number, or hide numbers."
    listed = ", ".join(f"{hint.number} {hint.label.text}" for hint in hints)
    return f"{count} on {target.label}: {listed}. Say click and a number."


def verify_show_hints(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    shown = ctx.notes.get(NOTE)
    if not isinstance(shown, Shown) or not shown.hints:
        return False, said
    try:
        gone = _gone(ctx, shown)
    except Exception:
        return False, "could not check that the numbers are drawn"
    if gone:
        return False, "the numbers were not drawn"
    how = "drawn over the window" if shown.drawn else "said with their labels"
    return said.startswith(f"{len(shown.hints)} number"), f"{len(shown.hints)} labels numbered by OCR; {how}"


def run_hide_hints(_arguments: dict[str, str], ctx: Any) -> str:
    had = isinstance(ctx.notes.get(NOTE), Shown)
    forget(ctx)
    return "The numbers are hidden." if had else "No numbers were showing."


def verify_hide_hints(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    overlay = _overlay(ctx)
    try:
        gone = NOTE not in ctx.notes and (overlay is None or not overlay.showing())
    except Exception:
        return False, "could not check that the numbers are hidden"
    return gone, "no numbers kept or drawn" if gone else "numbers still drawn"


def _binding(hint: Hint, shown: Shown) -> dict[str, str]:
    """What a number stands for: its label's words, where that label was read (its top-left corner in the window's
    pixels) and the window.

    A label that only agrees ("OK", "Yes") does what the window around it asks, so in a window whose words send,
    delete or pay it carries those words ("ok … delete"), and its tier is theirs: a confirmation pressed by number
    waits for "approve submit" as the button that says delete would. In a dialog every confirming label
    (voice_os.clicks.confirm_label: "Continue", "Next", "Save") carries "in a dialog", which makes it tier 2, and the
    words of the dialog's title and text ("continue … in a dialog … push"), as "click continue" does by its words.
    """
    label = hint.label.text
    if (shown.dialog and confirm_label(label)) or set(label.split()) <= _AGREE:
        parts = [label, *([IN_DIALOG] if shown.dialog else []), *([" ".join(shown.risky)] if shown.risky else [])]
        label = " … ".join(parts)
    return {"label": label, "window": str(shown.wid), "place": f"{hint.label.left},{hint.label.top}"}


def bind_click_hint(arguments: dict[str, str], ctx: Any) -> str:
    """Before the tier and any approval: the number becomes what it stands for (_binding); "" when bound, else what
    to say. Arguments that are not an unbound click by number are left as they are, for the argument check."""
    raw = arguments.get("number", "")
    if [arguments.get(key) for key in BOUND] != [UNBOUND] * len(BOUND) or not _NUMBER.fullmatch(raw):
        return ""
    shown = ctx.notes.get(NOTE)
    if not isinstance(shown, Shown):
        return "No numbers are showing. Say show numbers first."
    if _gone(ctx, shown):
        forget(ctx)
        return "The numbers are no longer on the screen. Say show numbers again."
    stale = _stale(ctx.desktop, shown)
    if stale:
        forget(ctx)
        return f"{stale} Say show numbers again."
    hint = shown.hint(int(raw))
    if hint is None:
        return f"There is no number {raw}. The numbers go from 1 to {len(shown.hints)}."
    arguments.update(_binding(hint, shown))
    return ""


def _still_there(old: Label, found: list[Label]) -> Label | None:
    """The same label read again at about the same place, or None."""
    reach = max(MOVED, old.height // 2)
    for label in found:
        if label.text == old.text and abs(label.left - old.left) <= reach and abs(label.top - old.top) <= reach:
            return label
    return None


def run_click_hint(arguments: dict[str, str], ctx: Any) -> str:
    desktop = ctx.desktop
    ctx.notes.pop(CLICKED, None)
    value = int(arguments["number"])
    shown = ctx.notes.get(NOTE)
    if not isinstance(shown, Shown):
        return "No numbers are showing. Say show numbers first."
    hint = shown.hint(value)
    if hint is None or any(arguments.get(key) != bound for key, bound in _binding(hint, shown).items()):
        # Shown again since this was asked or approved, and number ``value`` now stands for another control.
        return "The numbers changed, so I did not click. Say show numbers again."
    label = hint.label.text
    try:
        gone = _gone(ctx, shown)
    except Exception:
        return "I could not check that the numbers are still on the screen, so I did not click."
    if gone:
        forget(ctx)
        return "The numbers are no longer on the screen, so I did not click. Say show numbers again."
    stale = _stale(desktop, shown)
    if stale:
        forget(ctx)
        return f"{stale} I did not click. Say show numbers again."
    if ctx.screen is None:
        return "I cannot read the screen."
    active = desktop.active_window()
    if active is None or active.id != shown.wid:
        desktop.activate(shown.wid)
        active = desktop.active_window()
    if active is None or active.id != shown.wid:
        return f"{shown.app} did not take focus, so I did not click."
    menu = _menu_problem(desktop, shown.wid, shown.app,
                         f"{shown.app} has a menu open, which may cover number {value}, so I did not click. "
                         f"Close it, then say click {value} again.")
    if menu:
        return menu
    ctx.cancel.check()
    overlay = _overlay(ctx)
    if overlay is not None:
        # The window is read again without the badges over it.
        overlay.hide()
    words = ctx.screen.control_words(shown.wid, cancel=ctx.cancel)
    ctx.cancel.check()
    if robot_page(active.title, words):
        # A puzzle can open over the page without changing its title.
        forget(ctx)
        return "The page now shows a robot check, which I do not answer, so I did not click."
    fresh = _still_there(hint.label, labels(words))
    if fresh is None:
        forget(ctx)
        return f"Number {value}, {label}, is not where it was, so I did not click. Say show numbers again."
    snapshot = ClickTarget(shown.wid, active.title, shown.app, shown.geometry, shown.wid, shown.geometry)
    problem = snapshot.problem(desktop)
    if problem:
        forget(ctx)
        return problem
    x, y = fresh.centre
    desktop.point(x, y, window=shown.wid)
    ctx.cancel.check()
    before = take(desktop, shown.wid)
    ctx.cancel.check()
    # The pointer on the label can open a menu (a menu bar with another menu open does).
    problem = snapshot.problem(desktop) or _menu_problem(desktop, shown.wid, shown.app,
                                                         f"A menu opened in {shown.app}, so I did not click.")
    if problem:
        forget(ctx)
        return problem
    desktop.click(x, y, window=shown.wid)
    forget(ctx)
    # The click path's verdict (voice_os.visualcheck): a window that went away proves nothing about the click.
    verdict = wait_for_change(desktop, shown.wid, before, time.monotonic() + clicks.CHANGE_SECONDS, ctx.cancel)
    reason = verdict.reason if verdict.kind == CHANGED else ""
    ctx.notes[CLICKED] = reason or (clicks.WINDOW_GONE if verdict.kind == GONE else "nothing changed after click")
    if verdict.kind == GONE:
        return (f"I clicked number {value}, {label}, in {shown.app}, and then its window was no longer shown, so I "
                "cannot confirm what the click did. Check it before trying again.")
    if not reason:
        return (f"I clicked number {value}, {label}, in {shown.app}, but nothing visible changed. "
                "Check it before trying again.")
    return f"Clicked number {value}, {label}, in {shown.app}."


def verify_click_hint(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    evidence = str(ctx.notes.get(CLICKED, said))
    # An unconfirmed click keeps its exact evidence: contracts read it as UNKNOWN, and it is never repeated.
    return said.startswith("Clicked number ") and evidence != "nothing changed after click", evidence


def _click_ok(arguments: dict[str, str]) -> bool:
    """A number from 1 to MAX_HINTS, either unbound (as parsed) or bound to a label, a window and a place."""
    if set(arguments) != {"number", *BOUND} or not _NUMBER.fullmatch(arguments["number"]):
        return False
    if not 1 <= int(arguments["number"]) <= MAX_HINTS:
        return False
    label, window, place = (arguments[key] for key in BOUND)
    if (label, window, place) == (UNBOUND, UNBOUND, UNBOUND):
        return True
    return (label != UNBOUND and 0 < len(label) <= 200 and label.isprintable()
            and re.fullmatch(r"[0-9]{1,12}", window) is not None
            and re.fullmatch(r"[0-9]{1,5},[0-9]{1,5}", place) is not None)


def _click_tier(arguments: dict[str, str]) -> int:
    label = arguments.get("label", UNBOUND)
    if label == UNBOUND:
        return 1
    # A confirming label in a dialog (_binding) is at least tier 2; its carried words may make it 3.
    return max(tier_for_label(label), 2 if f" … {IN_DIALOG}" in label else 1)


def _click_goal(arguments: dict[str, str]) -> str:
    # Read inside "Say approve submit to ...", so it stays lower case, as click_control's goal does.
    label = arguments.get("label", UNBOUND)
    if label == UNBOUND:
        return f"click number {arguments.get('number', '')} of the numbers on the screen"
    return f"click number {arguments.get('number', '')}, {label}"


def _no_arguments(arguments: dict[str, str]) -> bool:
    return arguments == {}


PACK = Pack(
    name="numbers on the screen",
    capabilities=(
        PackCapability(
            name="show_hints",
            tier=0,
            arguments=frozenset(),
            run=run_show_hints,
            verify=verify_show_hints,
            valid=_no_arguments,
            goal=lambda _arguments: "Number what can be clicked in the window in use.",
            timeout_s=45.0,
            idempotent=True,
            verify_level="effect",
            method="read",
            target_kind="window",
            expects="Numbers are drawn over the controls of the window in use.",
            retry_limit=0,
            effects=frozenset(),
            category="desktop-app-control", rollback="hide_hints", reversible="yes",
        ),
        PackCapability(
            name="hide_hints",
            tier=0,
            arguments=frozenset(),
            run=run_hide_hints,
            verify=verify_hide_hints,
            valid=_no_arguments,
            goal=lambda _arguments: "Hide the numbers.",
            timeout_s=5.0,
            idempotent=True,
            verify_level="effect",
            method="speech",
            target_kind="none",
            expects="No numbers are drawn or kept.",
            retry_limit=0,
            effects=frozenset(),
            category="desktop-app-control", rollback="show_hints", reversible="yes",
        ),
        PackCapability(
            name="click_hint",
            tier=1,
            arguments=frozenset({"number", *BOUND}),
            run=run_click_hint,
            verify=verify_click_hint,
            valid=_click_ok,
            goal=_click_goal,
            timeout_s=50.0,
            idempotent=False,
            tier_of=_click_tier,
            bind=bind_click_hint,
            verify_level="delivered",
            method="click",
            target_kind="window",
            expects="The control that number {number} stood for was clicked, and the window changed.",
            retry_limit=0,
            effects=frozenset({"pointer"}),
            category="desktop-app-control", rollback="", reversible="no",
        ),
    ),
    match=match,
    phrases=lambda: ("show numbers", "hide numbers"),
    claim=claim,
)
