"""Click a control by the words on it, in the window in use.

"click save", "press the sign in button", "click the second next". The window
under Voice OS is read with Tesseract, doubled and as sparse text so bordered
buttons read cleanly, and so is any menu or list it has open (those are
separate windows, and their items win over the window's own words); each
screenshot is deleted as soon as it is read. The spoken label must match
exactly one place, or a spoken ordinal picks one, top to bottom. Labels that send, buy, delete,
install or publish make the click tier 3, so it waits for "approve submit"
(the tier is computed here from the label, never from page text). A label
that is only part of a longer one with such a word ("save" in "Save and
Send") is not clicked: the whole label has to be said, so the approval
applies. A click
counts only when something visible changed afterwards: the title, the window
in front, or a 32x32 thumbnail taken with the pointer already on the control,
so a hover colour alone does not count. A click that changed nothing is
reported as unconfirmed and is never repeated.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Any

from voice_os.a11y import Control
from voice_os.dictation import window_in_use
from voice_os.screen import Word

CHANGE_SECONDS = 2.5
# Grey levels out of 255. A blinking caret moves a 32x32 thumbnail by well under this.
_PIXEL_STEP = 24
_PIXELS_CHANGED = 3
_MIN_CONFIDENCE = 30.0
ORDINALS = {"first": "1", "second": "2", "third": "3", "fourth": "4", "fifth": "5", "last": "last"}
# A label with one of these words sends, pays, deletes, installs or publishes something.
CONSEQUENTIAL = frozenset(
    {
        "send", "submit", "buy", "purchase", "pay", "order", "checkout", "delete", "remove", "erase",
        "discard", "publish", "post", "install", "uninstall", "confirm", "transfer", "merge", "deploy",
        "share", "subscribe", "unsubscribe", "donate", "reset", "empty", "trash", "agree", "accept",
        "allow", "authorize", "grant", "approve", "apply", "upload", "tweet", "reply",
    }
)
# Keys are pressed, not clicked; Enter is never pressed by voice.
KEY_LABELS = frozenset({"enter", "return", "escape", "tab", "space", "backspace"})
PRONOUNS = frozenset({"it", "that", "this", "there", "here"})


def tier_for_label(label: str) -> int:
    """1 for an ordinary control, 3 for one whose words send, pay, delete or publish."""
    return 3 if CONSEQUENTIAL.intersection(label.split()) else 1


def _plain(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.casefold())


def label_matches(words: list[Word], label: str) -> list[Word]:
    """Every place a line reads exactly the label's words in a row, top to bottom."""
    wanted = [_plain(part) for part in label.split() if _plain(part)]
    if not wanted:
        return []
    lines: dict[tuple[int, int, int], list[Word]] = {}
    for word in words:
        if word.conf >= _MIN_CONFIDENCE and _plain(word.text):
            lines.setdefault(word.line, []).append(word)
    found: list[Word] = []
    for line in lines.values():
        ordered = sorted(line, key=lambda item: item.left)
        texts = [_plain(item.text) for item in ordered]
        for start in range(len(texts) - len(wanted) + 1):
            if texts[start : start + len(wanted)] == wanted:
                chunk = ordered[start : start + len(wanted)]
                left = min(item.left for item in chunk)
                top = min(item.top for item in chunk)
                found.append(
                    Word(
                        text=label,
                        left=left,
                        top=top,
                        width=max(item.left + item.width for item in chunk) - left,
                        height=max(item.top + item.height for item in chunk) - top,
                        conf=min(item.conf for item in chunk),
                        line=chunk[0].line,
                        origin_x=chunk[0].origin_x,
                        origin_y=chunk[0].origin_y,
                    )
                )
    return sorted(found, key=lambda item: (item.top, item.left))


@dataclass(frozen=True)
class Look:
    """What a click is judged against."""

    title: str
    active: int | None
    picture: bytes


def _look(desktop: Any, wid: int) -> Look:
    try:
        title = str(desktop.title(wid) or "")
    except Exception:
        title = ""
    try:
        active = desktop.active_window()
    except Exception:
        active = None
    try:
        picture = bytes(desktop.thumbnail(wid) or b"")
    except Exception:
        picture = b""
    return Look(title, getattr(active, "id", None), picture)


def _title(desktop: Any, wid: int) -> str:
    try:
        return str(desktop.title(wid) or "")
    except Exception:
        return ""


def changed(before: Look, after: Look) -> str:
    """Why the window counts as changed, or "" when it does not."""
    if after.title != before.title:
        return "title changed"
    if after.active != before.active:
        return "another window came to the front"
    if before.picture and len(after.picture) == len(before.picture):
        moved = sum(1 for old, new in zip(before.picture, after.picture) if abs(old - new) > _PIXEL_STEP)
        if moved >= _PIXELS_CHANGED:
            return f"{moved} of {len(before.picture)} thumbnail pixels changed"
    return ""


# Words closer than this many word heights read as one label ("save and send"); separate controls sit further apart.
_SAME_LABEL_GAP = 0.6


def _spoken_words(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))


def control_text(words: list[Word], match: Word) -> str:
    """The whole label a match sits in: the words of its line that run on from it without a control-sized gap."""
    line = sorted(
        (word for word in words if word.line == match.line and word.conf >= _MIN_CONFIDENCE and _plain(word.text)),
        key=lambda item: item.left,
    )
    inside = [
        index
        for index, word in enumerate(line)
        if word.left >= match.left and word.left + word.width <= match.left + match.width
    ]
    if not inside:
        return _spoken_words(match.text)

    def joined(left: Word, right: Word) -> bool:
        return right.left - (left.left + left.width) <= _SAME_LABEL_GAP * max(left.height, right.height)

    first, last = inside[0], inside[-1]
    while first > 0 and joined(line[first - 1], line[first]):
        first -= 1
    while last + 1 < len(line) and joined(line[last], line[last + 1]):
        last += 1
    return " ".join(_spoken_words(word.text) for word in line[first : last + 1])


@dataclass(frozen=True)
class Place:
    """Where a spoken label was found: the window whose pixels ``word`` is in (None: the screen's), and the whole label."""

    where: int | None
    word: Word
    whole: str
    # The accessible role ("push button", "menu item") when the accessibility tree named it.
    role: str = ""


def _found(where: int, words: list[Word], label: str) -> list[Place]:
    return [Place(where, word, control_text(words, word)) for word in label_matches(words, label)]


def accessible_places(controls: list[Control], label: str) -> list[Place]:
    """Controls whose accessible name holds the label's words in a row, top to bottom; exact names win.

    An icon button has a name here ("Save", "Search") that no screenshot shows.
    """
    wanted = _spoken_words(label).split()
    if not wanted:
        return []
    exact: list[Place] = []
    partial: list[Place] = []
    boxes: set[tuple[int, int, int, int]] = set()
    for control in controls:
        words = _spoken_words(control.name).split()
        if not words or (control.x, control.y, control.width, control.height) in boxes:
            continue
        place = Place(
            None,
            Word(text=control.name, left=control.x, top=control.y, width=control.width, height=control.height,
                 conf=100.0, line=(0, 0, 0)),
            " ".join(words),
            control.role,
        )
        if words == wanted:
            exact.append(place)
        elif any(words[start : start + len(wanted)] == wanted for start in range(len(words) - len(wanted) + 1)):
            partial.append(place)
        else:
            continue
        boxes.add((control.x, control.y, control.width, control.height))
    return sorted(exact or partial, key=lambda item: (item.word.top, item.word.left))


def _accessible(screen: Any, wid: int) -> list[Control]:
    reader = getattr(screen, "accessible_controls", None)
    if reader is None:
        return []
    try:
        return list(reader(wid))
    except Exception:
        return []


def _pick(places: list[Place], index: str) -> Place | None:
    if index == "last":
        return places[-1]
    if index.isdigit() and 1 <= int(index) <= len(places):
        return places[int(index) - 1]
    return None


def _which(places: list[Place], label: str) -> str:
    if all(place.role for place in places):
        roles = ", ".join(f"a {place.role}" for place in places[:-1]) + f" and a {places[-1].role}"
        return f"I see {len(places)} controls called {label}: {roles}. Say click the first {label}, or the second."
    return f"I see {len(places)} places that say {label}. Say click the first {label}, or the second."


def run_click(arguments: dict[str, str], ctx: Any) -> str:
    label = arguments["label"]
    index = arguments["index"]
    desktop = ctx.desktop
    ctx.notes.pop("click", None)
    ctx.notes.pop("click_via", None)
    target = window_in_use(desktop)
    if target is None:
        return "I cannot see a window to click in."
    if target.kind == "terminal":
        return "I will not click in the terminal."
    if ctx.screen is None:
        return "I cannot read the screen."
    active = desktop.active_window()
    if active is None or active.id != target.wid:
        # Activating a window that is already in front could close the menu it has open.
        desktop.activate(target.wid)
        active = desktop.active_window()
    if active is None or active.id != target.wid:
        return f"{target.label} did not take focus, so I did not click."
    ctx.cancel.check()
    seen = _title(desktop, target.wid)
    # Accessibility first: named buttons, menu items, links and tabs, icon buttons too.
    places = accessible_places(_accessible(ctx.screen, target.wid), label)
    via = "accessibility"
    if not places:
        via = "screen words"
        # An open menu or list, topmost first, wins over the window: a click outside a menu only closes it.
        places = [place for popup in desktop.popups(target.wid) for place in _found(popup, ctx.screen.control_words(popup), label)]
    if not places:
        places = _found(target.wid, ctx.screen.control_words(target.wid), label)
    if not places:
        return f"I cannot see {label} in {target.label}."
    if index == "only" and len(places) > 1:
        return _which(places, label)
    chosen = places[0] if index == "only" else _pick(places, index)
    if chosen is None:
        return f"I see only {len(places)} places that say {label}." if len(places) > 1 else f"I see only one {label}."
    beyond = CONSEQUENTIAL.intersection(chosen.whole.split()) - set(label.split())
    if beyond:
        # A click never presses more than was said: "click save" on "Save and Send" would send at tier 1.
        return f"That control says {chosen.whole}. Say click {chosen.whole} to press it; I will ask for approve submit."
    word, where = chosen.word, chosen.where
    x, y = word.left + word.width // 2, word.top + word.height // 2
    desktop.point(x, y, window=where)
    before = _look(desktop, target.wid)
    ctx.cancel.check()
    active = desktop.active_window()
    if active is None or active.id != target.wid:
        return f"{target.label} lost focus, so I did not click."
    if before.title != seen:
        # The page moved on between reading it and clicking: the place found may now be something else.
        return f"{target.label} changed while I was looking ({seen!r} became {before.title!r}), so I did not click. Say it again."
    desktop.click(x, y, window=where)
    end = time.monotonic() + CHANGE_SECONDS
    reason = ""
    while not reason and time.monotonic() < end:
        time.sleep(0.25)
        reason = changed(before, _look(desktop, target.wid))
    ctx.notes["click"] = reason or "nothing changed after click"
    ctx.notes["click_via"] = f"{chosen.role} by accessibility" if chosen.role else via
    if not reason:
        return f"I clicked {label} in {target.label}, but nothing visible changed. Check it before trying again."
    return f"Clicked {label} in {target.label}."


def verify_click(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    evidence = str(ctx.notes.get("click", said))
    found = ctx.notes.get("click_via")
    done = said.startswith("Clicked ") and evidence != "nothing changed after click"
    # An unconfirmed click keeps its exact evidence: contracts read it as UNKNOWN, never repeated.
    return done, f"{evidence}; found by {found}" if done and found else evidence
