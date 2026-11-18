"""What the window in use shows, as one list of elements from every source that can name them (Phase 9, first slice).

Three sources name the parts of a window, each with a box in screen pixels:

- the Bridge: the Voice OS Bridge add-on reports a Firefox page's controls (voice_os.bridge.BridgedScreen.page_controls);
- accessibility: the program's accessibility tree names its controls, icon buttons included (voice_os.a11y.controls_in);
- OCR: Tesseract reads the words drawn on the window (voice_os.screen.Screen.control_words), grouped into phrases as
  "show numbers" groups them (voice_os.hints.readable_runs): words on one row closer than 0.6 of a word's height are
  one label, and a row that may hold a secret gives no phrase at all.

perceive() fuses them into one list of UIElement. Two elements of different sources are the same thing when their
boxes overlap with an intersection over union of at least 0.5, or when words read from the screen lie inside a named
control of leaf size, or inside a larger one whose name holds them (same_place); the element of the more exact
source is kept: the Bridge, then accessibility, then OCR. Where two sources disagree about a place, the exact
source's name stands. locate() finds elements by the words said, with
the click's rules (voice_os.clicks): exact names win over names that only hold the words, and a name whose words send,
pay, delete or install is clicked only after "approve submit" (tier_for_label), even when only part of it was said.

Nothing here clicks or moves the pointer. Names are data: page and screen text never sets a tier or becomes a command.
The spoken paths: "what can i click" lists the fused elements and where they came from (run_list_controls), and
"where is the save button" says where one is and which source saw it, or that it is not visible (run_locate), from a
fresh reading only, with names in quotes. Neither reads a terminal's words: terminals are never numbered or read for
controls (voice_os.hints). Stop reaches every read: the token is checked around each source and goes to the OCR reader,
whose helpers it tracks.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from voice_os.cancel import Cancelled, CancelToken
from voice_os.clicks import (
    EXACT, PRONOUNS, _plain, _spoken_words, consequential, name_fit, tier_for_label,
)
from voice_os.dictation import window_in_use
from voice_os.hints import MAX_WORDS, readable_runs
from voice_os.packs import Match, Pack, PackCapability
from voice_os.screen import Word

BRIDGE, ACCESSIBILITY, OCR = "bridge", "accessibility", "ocr"
# Most exact first: where two sources report one place, the earlier source's element is kept.
SOURCES = (BRIDGE, ACCESSIBILITY, OCR)
_RANK = {source: rank for rank, source in enumerate(SOURCES)}
# The role of words read from the screen: OCR cannot tell a button's label from other text.
TEXT = "text"
# Boxes overlapping at least this much are one object: the PASCAL VOC matching threshold (see iou).
SAME_PLACE = 0.5
# Words count as a named control's own label when this share of their box lies inside the control's box. A label's
# box and its button's box have a low IoU (a 30x14 "Save" inside an 80x30 button: 0.175), so IoU alone would keep both.
TEXT_INSIDE = 0.8
# A control is leaf-sized around words when it is at most this many word heights tall, and at most LEAF_MARGIN word
# heights wider than the words (leaf_sized): padding around one row of label, not a panel holding text.
LEAF_ROWS = 3
LEAF_MARGIN = 6


@dataclass(frozen=True)
class UIElement:
    """One part of window ``wid`` as one source reported it.

    ``box`` is (left, top, width, height) in screen pixels. ``role`` is the source's role name ("push button",
    "link"), or TEXT for words read from the screen. ``confidence`` is 1.0 for a control a program or page named, and
    the lowest of its words' OCR confidences over 100 for words read from the screen. ``observed_at`` is
    time.monotonic() and ``observed_wall`` time.time() just after the source was read: the element is what was there
    then, and goes stale as the window changes.
    """

    role: str
    name: str
    box: tuple[int, int, int, int]
    source: str
    confidence: float
    wid: int
    observed_at: float
    observed_wall: float

    def __post_init__(self) -> None:
        if self.source not in _RANK:
            raise ValueError(f"unknown source {self.source!r}")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(f"confidence {self.confidence} is not between 0 and 1")

    @property
    def center(self) -> tuple[int, int]:
        left, top, width, height = self.box
        return left + width // 2, top + height // 2


Clock = Callable[[], float]


def _named(found: Iterable[Any], source: str, wid: int, clock: Clock, wall: Clock) -> list[UIElement]:
    """Elements from controls with a role, a name and a box in screen pixels (voice_os.a11y.Control)."""
    at, when = clock(), wall()
    return [UIElement(str(item.role), str(item.name).strip(), (int(item.x), int(item.y), int(item.width),
                                                                int(item.height)), source, 1.0, wid, at, when)
            for item in found if str(item.name).strip() and int(item.width) > 0 and int(item.height) > 0]


def page_elements(screen: Any, wid: int, clock: Clock = time.monotonic, wall: Clock = time.time) -> list[UIElement]:
    """The page's controls the Bridge reports for window ``wid``; [] when the screen has no Bridge or it does not report
    this window's page now (BridgedScreen.page_controls says why in ``last_problem``). Cancelled is never swallowed."""
    reader = getattr(screen, "page_controls", None)
    if reader is None:
        return []
    try:
        found = reader(wid)
    except Cancelled:
        raise
    except Exception:
        return []
    return [] if found is None else _named(found, BRIDGE, wid, clock, wall)


def tree_elements(screen: Any, wid: int, clock: Clock = time.monotonic, wall: Clock = time.time) -> list[UIElement]:
    """The controls window ``wid``'s accessibility tree names. A screen with the Bridge reads its tree through
    ``tree_controls``, so the add-on is not asked twice; a plain one through ``accessible_controls``. Cancelled is
    never swallowed."""
    reader = getattr(screen, "tree_controls", None) or getattr(screen, "accessible_controls", None)
    if reader is None:
        return []
    try:
        found = list(reader(wid))
    except Cancelled:
        raise
    except Exception:
        return []
    return _named(found, ACCESSIBILITY, wid, clock, wall)


def phrase_element(run: list[Word], wid: int, at: float, when: float) -> UIElement:
    """One phrase read from the screen: its words joined, their box moved from the window's picture to the screen."""
    left = min(word.left for word in run)
    top = min(word.top for word in run)
    right = max(word.left + word.width for word in run)
    bottom = max(word.top + word.height for word in run)
    confidence = max(0.0, min(1.0, min(word.conf for word in run) / 100))
    box = (run[0].origin_x + left, run[0].origin_y + top, right - left, bottom - top)
    return UIElement(TEXT, " ".join(word.text for word in run), box, OCR, confidence, wid, at, when)


def word_elements(screen: Any, wid: int, clock: Clock = time.monotonic, wall: Clock = time.time,
                  cancel: CancelToken | None = None) -> list[UIElement]:
    """The phrases read on window ``wid`` (voice_os.hints.readable_runs over Screen.control_words), top to bottom.
    ``cancel`` goes to the reader, which tracks its screenshot and Tesseract helpers with it, so Stop ends them;
    Cancelled is never swallowed."""
    reader = getattr(screen, "control_words", None)
    if reader is None:
        return []
    try:
        words = list(reader(wid) if cancel is None else reader(wid, cancel=cancel))
    except (Cancelled, TypeError):
        # A reader that cannot take the token is a programming error, never "no words on the screen".
        raise
    except Exception:
        return []
    at, when = clock(), wall()
    found = [phrase_element(run, wid, at, when) for run in readable_runs(words)]
    return sorted(found, key=lambda element: (element.box[1], element.box[0]))


def iou(first: tuple[int, int, int, int], second: tuple[int, int, int, int]) -> float:
    """Intersection over union of two boxes (left, top, width, height): the Jaccard index of their pixel sets
    (P. Jaccard, "The distribution of the flora in the alpine zone", New Phytologist 11(2):37-50, 1912), the overlap
    test that matches detections to objects in PASCAL VOC (M. Everingham et al., "The PASCAL Visual Object Classes
    (VOC) Challenge", IJCV 88(2):303-338, 2010), where 0.5 or more is the same object."""
    overlap = _overlap(first, second)
    if overlap == 0:
        return 0.0
    return overlap / (first[2] * first[3] + second[2] * second[3] - overlap)


def inside(inner: tuple[int, int, int, int], outer: tuple[int, int, int, int]) -> float:
    """The share of ``inner``'s area that lies inside ``outer``: 1.0 when wholly inside."""
    area = inner[2] * inner[3]
    return _overlap(inner, outer) / area if area > 0 else 0.0


def _overlap(first: tuple[int, int, int, int], second: tuple[int, int, int, int]) -> int:
    if min(first[2], first[3], second[2], second[3]) <= 0:
        return 0
    width = min(first[0] + first[2], second[0] + second[2]) - max(first[0], second[0])
    height = min(first[1] + first[3], second[1] + second[3]) - max(first[1], second[1])
    return width * height if width > 0 and height > 0 else 0


def leaf_sized(control: tuple[int, int, int, int], words: tuple[int, int, int, int]) -> bool:
    """True when ``control`` is no bigger than a control whose label is ``words``: at most LEAF_ROWS of the words'
    height tall, and at most LEAF_MARGIN word heights wider than them. A button, a tab or a check box around its label
    is; a card, a panel or a document holding words is not (a heuristic of this project, measured on the boxes of
    tests/test_perception.py: an 80x30 button around a 30x14 label, a 24-pixel row around 20-pixel words)."""
    height = max(1, words[3])
    return control[3] <= LEAF_ROWS * height and control[2] <= words[2] + LEAF_MARGIN * height


def _holds_words(control: UIElement, words: UIElement) -> bool:
    """True when the words read are words of the control's name, in a row (voice_os.clicks.name_fit)."""
    read = [_plain(part) for part in words.name.split() if _plain(part)]
    return bool(name_fit([_plain(part) for part in control.name.split() if _plain(part)], read))


def same_place(kept: UIElement, other: UIElement) -> bool:
    """True when ``other`` is the thing ``kept`` already reports: their boxes overlap with an IoU of SAME_PLACE or
    more, or ``other`` is words read inside ``kept`` (TEXT_INSIDE of the words' box) that are its label: ``kept``'s
    name holds the words read, or ``kept`` is a named control of leaf size (leaf_sized) and the words add no word that
    sends, pays or deletes (voice_os.clicks.consequential) to its name. Words inside a large element that its name does
    not hold ("Delete" on a card named "Weekly report"), and risky words drawn on a control named otherwise ("Pay now"
    on "Next"), are their own element, never its label."""
    words_on = other.source == OCR and kept.source != OCR
    if words_on and not _holds_words(kept, other) and consequential(other.name.split()) - consequential(
            kept.name.split()):
        # Drawn words that send, pay or delete are never hidden by a gentler name ("Delete" on "Archive"), however
        # tightly their box fits the control's.
        return False
    if iou(kept.box, other.box) >= SAME_PLACE:
        return True
    if not words_on or inside(other.box, kept.box) < TEXT_INSIDE:
        return False
    return _holds_words(kept, other) or leaf_sized(kept.box, other.box)


def _risky_on(control: UIElement, words: list[UIElement]) -> bool:
    """True when the words read on ``control``, taken together, add a word or phrase that sends, pays or deletes
    (voice_os.clicks.consequential) that its name does not say, and its name does not hold them."""
    joined = " ".join(word.name for word in words)
    phrase = UIElement(TEXT, joined, control.box, OCR, 0.0, control.wid, 0.0, 0.0)
    return not _holds_words(control, phrase) and bool(consequential(joined.split()) - consequential(control.name.split()))


def _joined_on_controls(elements: list[UIElement]) -> list[UIElement]:
    """``elements`` with the OCR runs that lie on one leaf-sized named control joined into one phrase, in reading order,
    when together they send, pay or delete and the control's name does not say so (_risky_on): a wide gap a page draws
    ("Check   out", "Close   account") cuts a risky phrase into harmless halves, and each half alone would be taken
    for the control's label. The joined phrase is then never the control's (same_place), so it is found and tiered."""
    joined: dict[UIElement, UIElement] = {}
    for control in (element for element in elements if element.source != OCR):
        on = [element for element in elements
              if element.source == OCR and element not in joined and inside(element.box, control.box) >= TEXT_INSIDE]
        if len(on) < 2:
            continue
        on.sort(key=lambda word: ((word.box[1] + word.box[3] // 2) // max(1, word.box[3]), word.box[0]))
        left, top = min(word.box[0] for word in on), min(word.box[1] for word in on)
        right = max(word.box[0] + word.box[2] for word in on)
        bottom = max(word.box[1] + word.box[3] for word in on)
        # Only on a control of leaf size around the words: a card or a panel holds phrases of its own.
        if not leaf_sized(control.box, (left, top, right - left, bottom - top)) or not _risky_on(control, on):
            continue
        phrase = UIElement(TEXT, " ".join(word.name for word in on), (left, top, right - left, bottom - top), OCR,
                           min(word.confidence for word in on), control.wid, min(word.observed_at for word in on),
                           min(word.observed_wall for word in on))
        for word in on:
            joined[word] = phrase
    result: list[UIElement] = []
    for element in elements:
        element = joined.get(element, element)
        if element not in result:
            result.append(element)
    return result


def fuse(*sources: Iterable[UIElement]) -> list[UIElement]:
    """One list from several sources' elements. An element is left out when an element of a more exact source (SOURCES
    order) reports the same place (same_place), whatever the two names say: the Bridge and the accessibility tree name
    a control exactly, OCR reads only what is drawn. Elements of one source are all kept, in their order; the list
    holds the Bridge's, then accessibility's, then OCR's."""
    kept: list[UIElement] = []
    for element in sorted(_joined_on_controls([element for group in sources for element in group]),
                          key=lambda item: _RANK[item.source]):
        if not any(other.source != element.source and same_place(other, element) for other in kept):
            kept.append(element)
    return kept


def perceive(screen: Any, wid: int, *, words: bool = True, clock: Clock = time.monotonic,
             wall: Clock = time.time, cancel: CancelToken | None = None) -> list[UIElement]:
    """Every element of window ``wid`` that the screen's sources report, fused (fuse). ``words`` False leaves OCR out,
    for a caller that needs only named controls. ``cancel`` is checked before and after every source and passed to the
    OCR reader (word_elements): after Stop no further source is read and Cancelled is raised."""
    check = cancel.check if cancel is not None else (lambda: None)
    check()
    found = [page_elements(screen, wid, clock, wall)]
    check()
    found.append(tree_elements(screen, wid, clock, wall))
    check()
    if words:
        found.append(word_elements(screen, wid, clock, wall, cancel))
        check()
    return fuse(*found)


@dataclass(frozen=True)
class Found:
    """An element whose name holds the words said: ``exact`` when it says nothing else. ``whole`` is its whole name as
    spoken words, which is what a click on it would press."""

    element: UIElement
    exact: bool
    whole: str

    @property
    def tier(self) -> int:
        """The tier of clicking it (voice_os.clicks.tier_for_label on its whole name): 3 when its words send, pay,
        delete, install, publish or download."""
        return tier_for_label(self.whole)

    def beyond(self, label: str) -> set[str]:
        """Consequential words of its whole name that ``label`` does not say ("send" in "Save and Send" for "save"):
        saying the label alone never presses them (voice_os.clicks.run_click refuses and asks for the whole name)."""
        return consequential(self.whole.split()) - consequential(label.split())


def locate(elements: Iterable[UIElement], label: str) -> list[Found]:
    """The elements whose name holds the label's words in a row, top to bottom; exact names win over longer ones.

    The click's rules, by source: a named control's words are compared as voice_os.clicks.accessible_places compares
    them, words read from the screen word by word as voice_os.clicks.label_matches does (letters and digits only, so
    "Save…" is "save"). An element at a box already found is not found again.
    """
    spoken, plain = _spoken_words(label).split(), [_plain(part) for part in label.split() if _plain(part)]
    exact: list[Found] = []
    partial: list[Found] = []
    boxes: set[tuple[int, int, int, int]] = set()
    for element in elements:
        if element.source == OCR:
            fit = name_fit([_plain(part) for part in element.name.split() if _plain(part)], plain)
        else:
            fit = name_fit(_spoken_words(element.name).split(), spoken)
        if not fit or element.box in boxes:
            continue
        boxes.add(element.box)
        (exact if fit == EXACT else partial).append(Found(element, fit == EXACT, _spoken_words(element.name)))
    return sorted(exact or partial, key=lambda found: (found.element.box[1], found.element.box[0]))


# Spoken group names for roles, in the order they are read out: the accessibility tree's names (AT-SPI), then the
# Bridge's (ARIA) where they differ.
_ROLE_GROUPS = (
    ("menus", {"menu"}),
    ("buttons", {"push button", "button", "toggle button"}),
    ("tabs", {"page tab", "tab"}),
    ("links", {"link"}),
    ("check boxes", {"check box", "radio button", "checkbox", "radio", "switch"}),
    ("lists", {"combo box", "combobox"}),
    ("menu items", {"menu item", "check menu item", "radio menu item", "menuitem"}),
    # Named by their labels, never their values (the add-on, browser-extension/voice-os-bridge/content.js); a click
    # on one only puts the cursor there (voice_os.clicks.field_places).
    ("text fields", {"textbox", "searchbox"}),
    ("options", {"option"}),
)
MAX_LISTED = 15
_LISTS = {BRIDGE: "the browser bridge lists", ACCESSIBILITY: "the accessibility tree lists"}
_FROM = {BRIDGE: "the browser bridge", ACCESSIBILITY: "the accessibility tree", OCR: "the screen's words"}


def _shown(name: str) -> str:
    return " ".join(name.split())[:40]


def _grouped(elements: list[UIElement], room: int) -> tuple[list[str], int]:
    """"buttons: Save, Open" for each role group, at most ``room`` names in all; and how many were listed."""
    parts: list[str] = []
    listed = 0
    for group, roles in _ROLE_GROUPS:
        names: list[str] = []
        for element in elements:
            name = _shown(element.name)
            if element.role in roles and name and name not in names:
                names.append(name)
        names = names[: max(0, room - listed)]
        if names:
            listed += len(names)
            parts.append(f"{group}: {', '.join(names)}")
    return parts, listed


def run_list_controls(_arguments: dict[str, str], ctx: Any) -> str:
    """What can be clicked by name in the window in use: the controls the Bridge and the accessibility tree name, each
    said with its source; for a window that names none, the short phrases read on it (not a terminal's)."""
    ctx.notes.pop("controls", None)
    ctx.notes.pop("controls_from", None)
    target = window_in_use(ctx.desktop)
    if target is None:
        return "I cannot see a window."
    if ctx.screen is None:
        return "I cannot read the screen."
    elements = perceive(ctx.screen, target.wid, words=False, cancel=ctx.cancel)
    if not elements:
        read = [] if target.kind == "terminal" else word_elements(ctx.screen, target.wid, cancel=ctx.cancel)
        ctx.cancel.check()
        names: list[str] = []
        for element in read:
            name = _shown(element.name)
            if len(element.name.split()) <= MAX_WORDS and name.casefold() not in {item.casefold() for item in names}:
                names.append(name)
        names = names[:MAX_LISTED]
        said = f"{target.label} does not list its controls to me. Say click and the words you see"
        if not names:
            return f"{said}, such as click save."
        ctx.notes["controls"] = len(names)
        ctx.notes["controls_from"] = _FROM[OCR]
        return f"{said}. I read these on the screen: {', '.join(names)}."
    sections: list[tuple[str, list[str]]] = []
    listed = 0
    for source in (BRIDGE, ACCESSIBILITY):
        parts, count = _grouped([element for element in elements if element.source == source], MAX_LISTED - listed)
        if parts:
            listed += count
            sections.append((source, parts))
    ctx.notes["controls"] = listed
    ctx.notes["controls_from"] = " and ".join(_FROM[source] for source, _parts in sections)
    if not sections:
        return f"{target.label} lists no named controls."
    if [source for source, _parts in sections] == [ACCESSIBILITY]:
        return f"In {target.label}, " + "; ".join(sections[0][1]) + ". Say click and a name."
    told = [f"{_LISTS[source]} {'; '.join(parts)}." for source, parts in sections]
    told[1:] = [line[:1].upper() + line[1:] for line in told[1:]]
    return f"In {target.label}, {' '.join(told)} Say click and a name."


def verify_list_controls(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    count = ctx.notes.get("controls")
    if not isinstance(count, int):
        return False, said
    return count > 0, f"{count} controls named, from {ctx.notes.get('controls_from') or 'no source'}"


# "where is the save button", "where's the sign in link", "where is settings on the screen". A role word or "on the
# screen" is needed: "where is the eiffel tower" stays a question for the local model.
_KINDS = r"(?:button|link|tab|box|field|bar|menu|icon|item|option|check box|checkbox)"
_ON_SCREEN = r"(?:on (?:the|my|this) (?:screen|page)|in (?:this|the) window)"
_WHERE = re.compile(rf"^(?:where is|where's|wheres) (?:the |my )?(?P<label>[a-z0-9][a-z0-9 .'-]{{0,39}}?)"
                    rf"(?: {_KINDS}(?: {_ON_SCREEN})?| {_ON_SCREEN})$")
_LABEL = re.compile(r"[a-z0-9][a-z0-9 .'-]{0,39}")
_NOT_LABELS = frozenset({"the", "my", "a", "an", "your", "its"})
LOCATE = "locate_control"
_BY = {BRIDGE: "The browser bridge reported it from the page.", ACCESSIBILITY: "The accessibility tree names it."}
_ROLE_WORDS = {"textbox": "text box", "searchbox": "search box", "checkbox": "check box", "combobox": "combo box",
               "menuitem": "menu item", "radio": "radio button"}


def match(phrase: str) -> Match:
    found = _WHERE.match(phrase)
    if found is None:
        return None
    # No control's words end in "and": the speech model hears "sign in" as "sign and" (as voice_os.controls._click).
    label = re.sub(r" and$", " in", found.group("label").strip())
    if label in _NOT_LABELS:
        # "where is the menu", "where is my button": no words of a control were said.
        return None
    if label in PRONOUNS:
        return "Say the words on the control, such as where is the save button."
    return LOCATE, {"label": label}


def _label_ok(arguments: dict[str, str]) -> bool:
    return set(arguments) == {"label"} and _LABEL.fullmatch(arguments["label"]) is not None


def _place(element: UIElement, geometry: tuple[int, int, int, int] | None) -> str:
    """Where the element's middle is in the window, by thirds: "top left", "top", "middle", …; "" when outside or
    unknown."""
    if geometry is None or geometry[2] <= 0 or geometry[3] <= 0:
        return ""
    x, y = element.center
    across, down = (x - geometry[0]) / geometry[2], (y - geometry[1]) / geometry[3]
    if not (0 <= across <= 1 and 0 <= down <= 1):
        return ""
    row = "top" if down < 1 / 3 else "bottom" if down > 2 / 3 else ""
    column = "left" if across < 1 / 3 else "right" if across > 2 / 3 else ""
    return " ".join(part for part in (row, column) if part) or "middle"


def _geometry(desktop: Any, wid: int) -> tuple[int, int, int, int] | None:
    """The window's box on the screen; None when it cannot be read."""
    try:
        left, top, width, height = desktop.geometry(wid)
        return int(left), int(top), int(width), int(height)
    except Exception:
        return None


def _at(place: str) -> str:
    return "in the middle" if place == "middle" else f"at the {place}"


def _what(element: UIElement) -> str:
    if element.source == OCR:
        return "text"
    role = _ROLE_WORDS.get(element.role, element.role)
    return f"{'an' if role[:1] in 'aeiou' else 'a'} {role}"


def _by(element: UIElement) -> str:
    if element.source == OCR:
        return f"I read it with OCR, at {round(element.confidence * 100)} percent confidence."
    return _BY[element.source]


def _quoted(name: str) -> str:
    """A name from a page, a program or the screen in double quotes, its own quotes made single (for the window and the
    transcript; speech does not voice quotes, so _called also says it with a spoken marker)."""
    return '"' + _shown(name).replace('"', "'") + '"'


def _called(element: UIElement) -> str:
    """What an element is and its name, with a spoken marker before the name: 'a push button labelled "Save"', 'text
    that reads "Open"'. A listener hears where the page's words start, so they are not heard as Voice OS's own."""
    marker = "that reads" if element.source == OCR else "labelled"
    return f"{_what(element)} {marker} {_quoted(element.name)}"


def _title(desktop: Any, wid: int) -> str | None:
    try:
        return str(desktop.title(wid) or "")
    except Exception:
        return None


# What "where is" says only about elements read at most this long ago (UIElement.observed_at): the Bridge and the
# tree answer within 2 s each and Tesseract in under 1 s on this laptop, so an older element is from a slow read the
# window may have outlived.
FRESH_SECONDS = 10.0
_NOT_SEEN = "not visible"
_CHANGED = "window changed while read"
_STALE = "read too long ago"


def run_locate(arguments: dict[str, str], ctx: Any) -> str:
    """Where the control with these words is in the window in use, which source saw it, and whether clicking it waits
    for "approve submit"; or that it is not visible. Read only: nothing is pointed at or clicked.

    Only a fresh reading is said: nothing when the window's title or box changed while it was read, and no element
    read more than FRESH_SECONDS ago. Only the title and the box are compared: a page that scrolls during the read
    keeps both, so its spoken position can be out of date (the click path reads the window again before it clicks).
    Names are said as data after a spoken marker (_called); no command is made from them: a name that holds more than
    the words said is described, never spoken back as "say click <name>"."""
    label = arguments["label"]
    ctx.notes.pop("located", None)
    target = window_in_use(ctx.desktop)
    if target is None:
        return "I cannot see a window."
    if ctx.screen is None:
        return "I cannot read the screen."
    seen = (_title(ctx.desktop, target.wid), _geometry(ctx.desktop, target.wid))
    found = locate(perceive(ctx.screen, target.wid, words=target.kind != "terminal", cancel=ctx.cancel), label)
    geometry = _geometry(ctx.desktop, target.wid)
    if (_title(ctx.desktop, target.wid), geometry) != seen:
        ctx.notes["located"] = _CHANGED
        return f"{target.label} changed while I read it, so I cannot say where {label} is. Ask again."
    now = time.monotonic()
    fresh = [item for item in found if now - item.element.observed_at <= FRESH_SECONDS]
    if found and not fresh:
        ctx.notes["located"] = _STALE
        return f"Reading {target.label} took too long to be sure where {label} is now. Ask again."
    found = fresh
    if not found:
        ctx.notes["located"] = _NOT_SEEN
        return f"I cannot see {label} in {target.label}."
    ctx.notes["located"] = "; ".join(
        f"{item.element.source} at {item.element.center[0]}, {item.element.center[1]}" for item in found)
    if len(found) > 1:
        shown = [_called(item.element)
                 + (f" {_at(_place(item.element, geometry))}" if _place(item.element, geometry) else "")
                 + f" ({_FROM[item.element.source]})" for item in found[:3]]
        more = f"; and {len(found) - 3} more" if len(found) > 3 else ""
        risky = [_quoted(item.element.name) for item in found if item.tier == 3]
        warn = f" Clicking the one labelled {' or '.join(risky)} waits for approve submit." if risky else ""
        return f"I see {len(found)} places called {label} in {target.label}: {'; '.join(shown)}{more}.{warn}"
    item = found[0]
    element = item.element
    place = _place(element, geometry)
    where = f"{_at(place)} of {target.label}" if place else f"in {target.label}"
    x, y = element.center
    said = f"There is {_called(element)} {where}, at {x}, {y} on the screen. {_by(element)}"
    if item.beyond(label):
        said += (" Its name holds more than the words you said. To press it, say click and its whole name; I will "
                 "ask for approve submit.")
    elif item.tier == 3:
        said += " Clicking it waits for approve submit."
    return said


def verify_locate(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    located = ctx.notes.get("located")
    if not isinstance(located, str):
        return False, said
    return located not in {_NOT_SEEN, _CHANGED, _STALE}, located


PACK = Pack(
    name="perception",
    capabilities=(
        PackCapability(
            name=LOCATE,
            tier=0,
            arguments=frozenset({"label"}),
            run=run_locate,
            verify=verify_locate,
            valid=_label_ok,
            goal=lambda arguments: f"Say where {arguments.get('label', '')} is on the screen.",
            timeout_s=45.0,
            private=True,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="window",
            expects="Where the {label} control is on the screen is said.",
            retry_limit=0,
            effects=frozenset(),
            category="desktop-app-control", rollback="", reversible="yes",
        ),
    ),
    match=match,
    phrases=lambda: ("where is the save button", "where is the search box"),
    commands="where is the <words on a control> button (or link, tab, box, menu, icon)",
)
