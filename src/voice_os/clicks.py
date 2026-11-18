"""Click a control by the words on it, in the window in use.

"click save", "press the sign in button", "click the second next". The window
under Voice OS is read with Tesseract, doubled and as sparse text so bordered
buttons read cleanly, and so is any menu or list it has open (those are
separate windows, and their items win over the window's own words); each
screenshot is deleted as soon as it is read. The spoken label must match
exactly one place, or a spoken ordinal picks one, top to bottom. Labels that send, buy, delete,
install, publish, download, commit or push make the click tier 3, so it waits for "approve submit"
(the tier is computed here from the label, never from page text). A label
that is only part of a longer one with such a word ("save" in "Save and
Send", "Save File", "add" in "Add to Firefox") is not clicked: the whole label has to be said, so the approval
applies. A control found by its accessible name is also judged by what it is, since a page (or a program) picks
that name: the words the screen shows on it, and from the browser bridge the words it shows, where its link leads
and the dialog or form it is in. When those name an effect the label does not, the click is tier 3, with those words
in the approval ("which the page also labels order"), or is refused when they appear only after the approval or only
on the screen (s1-click-target-from-page-controlled-name). Page words only ever raise the tier. A click
counts only when something visible changed afterwards: the title, the window
in front, or a 32x32 thumbnail taken with the pointer already on the control,
so a hover colour alone does not count (voice_os.visualcheck, which any
capability may use). A click that changed nothing, or after which its window
was no longer shown, is reported as unconfirmed and is never repeated.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Any

from voice_os.a11y import Control
from voice_os.cancel import Cancelled
from voice_os.dictation import window_in_use
from voice_os.screen import Word
from voice_os.visualcheck import (
    CHANGED, GONE, PIXEL_STEP, PIXELS_CHANGED, Signature, difference, take, wait_for_change,
)

CHANGE_SECONDS = 2.5
# The evidence of a click after which its window was no longer shown: unconfirmed (voice_os.contracts reads it as
# UNKNOWN, never repeated).
WINDOW_GONE = "window gone after click"
# The window signature and its comparison live in voice_os.visualcheck; voice_os.hints, menus and keyactions judge
# their own actions with its verdict (judge, wait_for_change), as run_click does. Older names kept for callers.
_PIXEL_STEP, _PIXELS_CHANGED = PIXEL_STEP, PIXELS_CHANGED
Look = Signature
changed = difference
_MIN_CONFIDENCE = 30.0
ORDINALS = {"first": "1", "second": "2", "third": "3", "fourth": "4", "fifth": "5", "last": "last"}
# A label with one of these words sends, pays, deletes, installs, publishes or downloads something.
# A download is tier 3, like install (WEB-011): the label cannot tell a file from an installer or a paid item, and
# the click lets a site write onto this computer, so it is never pressed without "approve submit".
# Git and publishing controls too: VS Code's "Sync Changes" and "Push" push commits, "Commit" records one (on
# GitHub's web editor, on the remote branch), GitHub's "Comment" posts in public and "Fork" makes a public copy, and
# "Replace" or "Overwrite" changes files. The command path refuses git commit and git push outright (commands.py);
# their buttons must not be the way around it at tier 1.
CONSEQUENTIAL = frozenset(
    {
        "send", "submit", "buy", "purchase", "pay", "order", "checkout", "delete", "remove", "erase",
        "discard", "publish", "post", "install", "uninstall", "confirm", "transfer", "merge", "deploy",
        "share", "subscribe", "unsubscribe", "donate", "reset", "empty", "trash", "agree", "accept",
        "allow", "authorize", "grant", "approve", "apply", "upload", "tweet", "reply", "download",
        "commit", "push", "sync", "comment", "fork", "replace", "overwrite",
        # Money, bookings, credentials, accounts, visibility and the machine itself (s1-click-label-wordlist-gaps):
        # a payment, a donation, a subscription or a sale; a booking; a revoked or deactivated credential or
        # account; a release or a change of who can see something; signing up; wiping, formatting, restarting or
        # shutting down; signing out (it can end unsaved work); an export writes the data out.
        "payment", "donation", "subscription", "sell", "book", "reserve", "reservation", "revoke", "deactivate",
        "unpublish", "release", "visibility", "register", "signup", "wipe", "format", "reboot", "restart",
        "shutdown", "poweroff", "logout", "signout", "export",
    }
)
# Labels of several words that do the same although none of their words does alone: Firefox's "Save File" downloads,
# an add-on page's "Add to Firefox" installs into this profile (a plain "save" or "add" stays an ordinary click), and
# GitHub's "Create pull request" (draft or not), "Create repository" and "Create issue" publish (a plain "create" and
# the "Pull requests" tab stay ordinary clicks). "Check out", "sign up", "sign out", "log out", "shut down", "power
# off" and "make public" are phrases because "check", "sign", "log", "shut", "power" and "make" are ordinary.
CONSEQUENTIAL_PHRASES = frozenset({("save", "file"), ("add", "to", "firefox"), ("pull", "request"),
                                   ("create", "repository"), ("create", "issue"), ("check", "out"), ("sign", "up"),
                                   ("sign", "out"), ("log", "out"), ("log", "off"), ("shut", "down"),
                                   ("power", "off"), ("make", "public"), ("make", "private")})
# A credential or an account is changed only with one of these words anywhere in the label: "Generate new token",
# "Change password", "Close my account". A bare "My account", "Password" field or "Keyboard" stays ordinary.
_CREDENTIALS = frozenset({"password", "passphrase", "passkey", "token", "key", "pin", "2fa"})
_CREDENTIAL_ACTIONS = frozenset({"change", "new", "generate", "regenerate", "rotate", "update", "set", "create",
                                 "add", "reset", "revoke", "remove", "delete", "disable", "enable"})
_ACCOUNT_ACTIONS = frozenset({"close", "disable", "cancel", "terminate", "suspend", "deactivate", "delete",
                              "remove"})
CONSEQUENTIAL_PAIRS = ((_CREDENTIALS, _CREDENTIAL_ACTIONS), (frozenset({"account"}), _ACCOUNT_ACTIONS))
# Lists that are opened, not acted on, whose names are plurals of the words above: Firefox's and the file manager's
# "Downloads", GitHub's "Commits" and "Releases" tabs, a site's "Orders", "Posts" or "Comments". They stay ordinary,
# as do the adjectives of a page's small print ("All rights reserved", "Registered", "Released").
_LISTS = frozenset({"downloads", "uploads", "commits", "releases", "orders", "posts", "comments", "replies",
                    "exports", "bookings", "reservations", "reserved", "registered", "released", "formatted"})

# Keys are pressed, not clicked; Enter is never pressed by voice.
KEY_LABELS = frozenset({"enter", "return", "escape", "tab", "space", "backspace"})
PRONOUNS = frozenset({"it", "that", "this", "there", "here"})


def _bases(token: str) -> list[str]:
    """The token and the words it may be an inflection of: "deleting" delete, "sends" send, "applied" apply,
    "submitted" submit. A list's name (_LISTS) is only itself."""
    found = [token]
    if token in _LISTS or len(token) < 4:
        return found
    for suffix, endings in (("ies", ("y",)), ("ied", ("y",)), ("ing", ("", "e")), ("ed", ("", "e")),
                            ("es", ("", "e")), ("s", ("",))):
        if token.endswith(suffix):
            stem = token[: -len(suffix)]
            found += [stem + ending for ending in endings]
            if suffix in {"ing", "ed"} and len(stem) > 2 and stem[-1] == stem[-2]:
                found.append(stem[:-1])
    return found


def _base(token: str) -> str:
    """The consequential word a token is a form of, or the token itself."""
    return next((base for base in _bases(token) if base in CONSEQUENTIAL), token)


def _phrase_base(token: str) -> str:
    """The word of a phrase or pair a token is a form of ("checking" check, "passwords" password), or the token."""
    words = {word for phrase in CONSEQUENTIAL_PHRASES for word in phrase}
    words |= {word for nouns, verbs in CONSEQUENTIAL_PAIRS for word in nouns | verbs}
    return next((base for base in _bases(token) if base in words), token)


def consequential(words: list[str]) -> set[str]:
    """The words of a label, and its phrases of several words, that make clicking it consequential, as they are
    written in the label (a phrase or pair joined by spaces). Inflections count: "deleting", "sends"."""
    tokens = [token for word in words for token in re.findall(r"[a-z0-9]+", word.casefold())]
    found = {token for token in tokens if _base(token) in CONSEQUENTIAL}
    bases = [_phrase_base(token) for token in tokens]
    for phrase in CONSEQUENTIAL_PHRASES:
        size = len(phrase)
        for start in range(len(bases) - size + 1):
            if tuple(bases[start : start + size]) == phrase:
                found.add(" ".join(tokens[start : start + size]))
    for nouns, verbs in CONSEQUENTIAL_PAIRS:
        noun = next((index for index, base in enumerate(bases) if base in nouns), None)
        verb = next((index for index, base in enumerate(bases) if base in verbs), None)
        if noun is not None and verb is not None:
            found.add(" ".join(tokens[index] for index in sorted({verb, noun})))
    return found


# Words of a label that close, quit or save what is open, as whole words (I-3, Ahmad: "Normalize equivalent UI and
# keyboard operations"; docs/gios/phase-c/I3_EQUIVALENT_TIERS.md): the keys that do the same are tier 2
# (voice_os.keyactions._CHANGES: Ctrl+W, Alt+F4, Ctrl+Q, Ctrl+S), and so is close_window, so the click is too. A menu's
# "Exit" quits. A "Closed" filter or a "Saved" list is another word and stays ordinary.
CLOSES = frozenset({"close", "quit", "exit", "save"})


def tier_for_label(label: str) -> int:
    """1 for an ordinary control; 2 for one that closes, quits, exits or saves (CLOSES); 3 for one whose words send,
    pay, delete, install, publish, download, commit or push."""
    if consequential(label.split()):
        return 3
    return 2 if CLOSES.intersection(re.findall(r"[a-z0-9]+", label.casefold())) else 1


# Labels that only agree to, or go on with, what the window around them asks (s1-confirm-label-not-escalated-by-
# window): "Push 3 commits to origin/main?  Cancel  Continue". In a dialog such a label carries the consequential
# words of the dialog's title and text, and is at least tier 2 there; in an ordinary window a label that only agrees
# (AGREE) carries the window's words, as a web page's "Delete this repository?  OK" asks. The words are read by
# code from the window (bind_click_context), never taken from a model, and they only ever raise the tier.
AGREE = frozenset({"ok", "okay", "yes"})
CONFIRM_LABELS = AGREE | frozenset({"continue", "proceed", "done", "next", "got it", "save", "confirm"})
# How many of the window's consequential words a confirming label carries.
CONTEXT_WORDS = 3
# What voice_os.hints adds to a number's label in a dialog, so its tier is the dialog's.
IN_DIALOG = "in a dialog"
# Firefox's and Chromium's file chooser (their own dialog, or the desktop portal's): the file picked there is handed
# to the web page, an upload, so nothing is clicked in it (s1-file-chooser-upload-tier-1).
CHOOSER_REFUSAL = ("I do not click in a browser's file chooser: the file picked there goes to the web page. "
                   "Pick it yourself, or say press escape.")
_BROWSERS = ("firefox", "librewolf", "chromium", "chrome", "brave", "vivaldi", "opera", "epiphany")
_CHOOSER_TITLE = re.compile(r"\b(?:file upload|upload|(?:open|choose|select) (?:a )?files?)\b")


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.casefold())


def confirm_label(label: str) -> bool:
    """True for a label that only agrees or goes on ("OK", "Continue", "Next", "Got it"), before any words a number's
    label carries after "…"."""
    return " ".join(_tokens(label.split("…")[0])) in CONFIRM_LABELS


def in_order(tokens: list[str]) -> list[str]:
    """The consequential words and phrases of ``tokens`` (consequential), in the order they first come."""

    def first(item: str) -> int:
        words = item.split()
        # A pair ("new … token") need not be in a row: it comes where its first word does.
        return next((start for start in range(len(tokens)) if tokens[start : start + len(words)] == words),
                    next((start for start, token in enumerate(tokens) if token == words[0]), len(tokens)))

    return sorted(consequential(tokens), key=first)


def _window_kind(desktop: Any, wid: int) -> str:
    try:
        return str(desktop.window_kind(wid) or "")
    except Exception:
        return ""


def browser_file_chooser(desktop: Any, wid: int, title: str) -> bool:
    """True when the window is a browser's file chooser: a browser's dialog titled as one ("File Upload", "Open
    File"), or the desktop portal's chooser for an upload."""
    try:
        classes = str(desktop.wm_class(wid) or "").casefold()
    except Exception:
        classes = ""
    named = _CHOOSER_TITLE.search(" ".join(_tokens(title))) is not None
    if "xdg-desktop-portal" in classes:
        return "upload" in _tokens(title)
    return named and _window_kind(desktop, wid) == "dialog" and any(name in classes for name in _BROWSERS)


def observe_context(desktop: Any, screen: Any, wid: int, title: str, label: str, cancel: Any = None) -> str:
    """What the window says around a label, as code reads it: "dialog" or "window", and for a confirming label the
    consequential words it carries ("dialog with push"). A window's text is read only for a confirming label."""
    dialog = _window_kind(desktop, wid) == "dialog"
    kind = "dialog" if dialog else "window"
    if not confirm_label(label):
        return kind
    tokens: list[str] = []
    if dialog:
        tokens += _tokens(title)
    if dialog or " ".join(_tokens(label)) in AGREE:
        try:
            tokens += [token for word in _words(screen, wid, cancel) for token in _tokens(str(word.text))]
        except Cancelled:
            raise
        except Exception:
            # Unread, a dialog's label is still tier 2; an ordinary window's stays as its words make it.
            pass
    carried = [item for item in in_order(tokens) if item not in consequential(label.split())][:CONTEXT_WORDS]
    return f"{kind} with {', '.join(carried)}" if carried else kind


def context_tier(label: str, context: str) -> int:
    """The tier the window around a confirming label gives it: 3 when it carries consequential words, 2 in a dialog,
    else 1. Any other label, or no observation: 1 (its own words decide, tier_for_label)."""
    if not context or not confirm_label(label):
        return 1
    kind, _, carried = context.partition(" with ")
    return 3 if carried else 2 if kind == "dialog" else 1


def context_phrase(label: str, context: str) -> str:
    """How an ask names the window that raised a confirming label's tier: " in a dialog that says push", or ""."""
    if context_tier(label, context) <= 1:
        return ""
    kind, _, carried = context.partition(" with ")
    return f" in a {kind}" + (f" that says {carried}" if carried else "")


# Where run-together page words part: "deleteAccount", "DeleteAccount", "HTMLForm", "delete2".
_WORD_BREAK = re.compile(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])|(?<=[A-Za-z])(?=[0-9])|(?<=[0-9])(?=[A-Za-z])")


def page_items(text: str) -> list[str]:
    """The consequential words and phrases of page text about a control (its words, a link's or form's path), in
    order, without one that a longer one holds ("delete" beside "account delete"). Run-together words are parted
    first, so "/deleteAccount" says "delete account"."""
    items = in_order(_tokens(_WORD_BREAK.sub(" ", text)))
    return [item for item in items
            if not any(other != item and set(item.split()) <= set(other.split()) for other in items)]


def _uncovered(items: list[str], said: str) -> list[str]:
    """The items whose words are not all among the words ``said`` (the label, and what an approval named), as their
    inflections count ("deleting" covers "delete")."""
    allowed = {base for token in _tokens(said) for base in _bases(token)}
    return [item for item in items
            if not all(any(base in allowed for base in _bases(token)) for token in item.split())]


def control_phrase(arguments: dict[str, str]) -> str:
    """How an ask names what the page says about the control beyond its label: ", which the page also labels
    order", or ""."""
    control = str(arguments.get("control", ""))
    return f", which the page also labels {control}" if tier_for_label(control) >= 3 else ""


def _marked(screen: Any, wid: int, label: str, index: str) -> str:
    """What the controls the label would press carry beyond it, from the page (Control.context): the one an ordinal
    picks, else every match. Text fields are never judged by it: clicking one only puts the cursor there."""
    controls = _accessible(screen, wid)
    places = field_places(controls, label) or accessible_places(controls, label)
    picked = (places[0] if len(places) == 1 else None) if index == "only" else _pick(places, index) if places else None
    found: list[str] = []
    for place in [picked] if picked is not None else places:
        if place.role in _TEXT_ROLES:
            continue
        found += [item for item in _uncovered(page_items(place.context), label) if item not in found]
    # As many as an approval can name (registry's check); more are refused at the click (run_click).
    return ", ".join(found[:12])


def bind_click_context(arguments: dict[str, str], ctx: Any) -> str:
    """Before the tier and any approval: the window the click would land in is observed into ``context``, and what
    the page says about the control found beyond the label into ``control``, replacing any given, so the approval
    covers that dialog and that control; "" when bound, else what to say (a browser's file chooser)."""
    arguments.pop("context", None)
    arguments.pop("control", None)
    target = window_in_use(ctx.desktop)
    if target is None or target.kind == "terminal" or getattr(ctx, "screen", None) is None:
        # run_click says why it cannot click.
        return ""
    if browser_file_chooser(ctx.desktop, target.wid, target.title):
        return CHOOSER_REFUSAL
    label = str(arguments.get("label", ""))
    arguments["context"] = observe_context(ctx.desktop, ctx.screen, target.wid, target.title, label,
                                           getattr(ctx, "cancel", None))
    marked = _marked(ctx.screen, target.wid, label, str(arguments.get("index", "only")))
    if marked:
        arguments["control"] = marked
    return ""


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


# Words closer than this many word heights read as one label ("save and send"); separate controls sit further apart.
_SAME_LABEL_GAP = 0.6
# How a name holds the words said (name_fit).
EXACT, PARTIAL = "exact", "partial"


def _spoken_words(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))


def same_label(left: Word, right: Word) -> bool:
    """True when ``right`` runs on from ``left`` on one line without a control-sized gap: one label."""
    return right.left - (left.left + left.width) <= _SAME_LABEL_GAP * max(left.height, right.height)


def name_fit(words: list[str], wanted: list[str]) -> str:
    """EXACT when a name's words are the words said, PARTIAL when it holds them in a row ("save" in "save as"), ""
    otherwise. Exact names win over partial ones wherever controls are matched by name (accessible_places,
    voice_os.perception.locate)."""
    if not words or not wanted:
        return ""
    if words == wanted:
        return EXACT
    size = len(wanted)
    return PARTIAL if any(words[start : start + size] == wanted for start in range(len(words) - size + 1)) else ""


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
    first, last = inside[0], inside[-1]
    while first > 0 and same_label(line[first - 1], line[first]):
        first -= 1
    while last + 1 < len(line) and same_label(line[last], line[last + 1]):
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
    # What the page says about the control besides its name (Control.context): page text, only ever raising the tier.
    context: str = ""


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
        fit = name_fit(words, wanted)
        if not fit:
            continue
        place = Place(
            None,
            Word(text=control.name, left=control.x, top=control.y, width=control.width, height=control.height,
                 conf=100.0, line=(0, 0, 0)),
            " ".join(words),
            control.role,
            str(getattr(control, "context", "") or ""),
        )
        (exact if fit == EXACT else partial).append(place)
        boxes.add((control.x, control.y, control.width, control.height))
    return sorted(exact or partial, key=lambda item: (item.word.top, item.word.left))


def _source(screen: Any) -> tuple[str, str]:
    """Which source named the controls just read, as evidence: "the browser bridge" or "accessibility"; and why the
    bridge add-on was not used for a Firefox page ("" when it was, or there is none)."""
    source = str(getattr(screen, "last_source", "") or "")
    problem = str(getattr(screen, "last_problem", "") or "")
    return ("the browser bridge" if source == "browser bridge" else "accessibility"), problem


def _accessible(screen: Any, wid: int) -> list[Control]:
    reader = getattr(screen, "accessible_controls", None)
    if reader is None:
        return []
    try:
        return list(reader(wid))
    except Exception:
        return []


def _words(screen: Any, wid: int, cancel: Any) -> list[Word]:
    """Screen.control_words, given the step's token when there is one, so Stop ends its OCR helpers at once."""
    return list(screen.control_words(wid) if cancel is None else screen.control_words(wid, cancel=cancel))


def _shown(screen: Any, wid: int, box: Word, cancel: Any = None) -> str:
    """The words the screen shows inside a control's box (screen pixels), in reading order; "" when unread. Stop
    (``cancel``) is never taken for an unread screen."""
    try:
        words = _words(screen, wid, cancel)
    except Cancelled:
        raise
    except Exception:
        return ""
    inside = [word for word in words if word.conf >= _MIN_CONFIDENCE and _plain(word.text)
              and box.left <= word.cx < box.left + box.width and box.top <= word.cy < box.top + box.height]
    return " ".join(_spoken_words(word.text) for word in sorted(inside, key=lambda item: (item.line, item.left)))


def _risky_accessible_label(controls: list[Control], label: str) -> str:
    """Refuse incomplete popup words when accessibility names a consequential match.

    Popup identity is not known from the accessibility name alone. Disagreement
    must cause a refusal, not permission to discard the more complete label.
    """
    for control in controls:
        for place in accessible_places([control], label):
            if consequential(place.whole.split()) - consequential(label.split()):
                return f"A matching control says {place.whole}. Say click {place.whole}; I will ask for approve submit."
    return ""


def _pick(places: list[Place], index: str) -> Place | None:
    if index == "last":
        return places[-1]
    if index.isdigit() and 1 <= int(index) <= len(places):
        return places[int(index) - 1]
    return None


@dataclass(frozen=True)
class ClickTarget:
    """Window and menu coordinates observed before reading their controls.

    This is a conservative identity check, not an atomic desktop snapshot:
    title/geometry changes invalidate the OCR coordinates instead of causing
    an automatic retry on a different page.
    """

    wid: int
    title: str
    label: str
    geometry: tuple[int, int, int, int]
    where: int | None
    control_geometry: tuple[int, int, int, int]

    def problem(self, desktop: Any) -> str:
        try:
            if not desktop.viewable(self.wid) or desktop.geometry(self.wid) != self.geometry:
                return f"{self.label} changed, so I did not click."
            if self.where is not None and self.where != self.wid:
                if self.where not in desktop.popups(self.wid) or desktop.geometry(self.where) != self.control_geometry:
                    return "The menu changed, so I did not click."
            active = desktop.active_window()
            if active is None or active.id != self.wid:
                return f"{self.label} lost focus, so I did not click."
            if active.title != self.title:
                return f"The page or window changed in {self.label}, so I did not click."
        except Exception:
            return f"I could not check {self.label}, so I did not click."
        return ""


def _which(places: list[Place], label: str) -> str:
    if all(place.role for place in places):
        roles = ", ".join(f"a {place.role}" for place in places[:-1]) + f" and a {places[-1].role}"
        return f"I see {len(places)} controls called {label}: {roles}. Say click the first {label}, or the second."
    return f"I see {len(places)} places that say {label}. Say click the first {label}, or the second."


# "find the search box": the label's last word says the control is a text field; the rest names it.
_FIELD_WORDS = frozenset({"box", "field", "bar"})
# Text fields as the bridge add-on and the accessibility tree name their roles.
_TEXT_ROLES = frozenset({"textbox", "searchbox", "combobox", "text", "entry", "combo box"})


def field_places(controls: list[Control], label: str) -> list[Place]:
    """For a label such as "search box": the text fields named by the words before "box" (a "Search" button is not
    one); [] when the label does not end with a field word or no field matches."""
    words = label.split()
    if len(words) < 2 or words[-1] not in _FIELD_WORDS:
        return []
    return [place for place in accessible_places(controls, " ".join(words[:-1])) if place.role in _TEXT_ROLES]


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
    if browser_file_chooser(desktop, target.wid, target.title):
        return CHOOSER_REFUSAL
    if confirm_label(label):
        # The window is read again: a dialog that now asks more than the one this was asked and approved in.
        bound = context_tier(label, arguments.get("context", ""))
        now = context_tier(label, observe_context(desktop, ctx.screen, target.wid, target.title, label,
                                                     ctx.cancel))
        if now > bound:
            asked = "approve submit" if now >= 3 else "approve"
            return (f"The window around {label} in {target.label} asks more than before, so I did not click. "
                    f"Say click {label} again; I will ask for {asked}.")
    active = desktop.active_window()
    if active is None or active.id != target.wid:
        # Activating a window that is already in front could close the menu it has open.
        desktop.activate(target.wid)
        active = desktop.active_window()
    if active is None or active.id != target.wid:
        return f"{target.label} did not take focus, so I did not click."
    ctx.cancel.check()
    bounds = {target.wid: desktop.geometry(target.wid)}
    accessible = _accessible(ctx.screen, target.wid)
    named_by, bridge_problem = _source(ctx.screen)
    ctx.cancel.check()
    # Open menu matches win: activating a toolbar behind a menu just closes it.
    places: list[Place] = []
    via = "screen words"
    for popup in desktop.popups(target.wid):
        ctx.cancel.check()
        bounds[popup] = desktop.geometry(popup)
        places.extend(_found(popup, ctx.screen.control_words(popup, cancel=ctx.cancel), label))
    ctx.cancel.check()
    if not places:
        # A field by what it is ("search box"): text fields only, before any control that just says the words.
        places = field_places(accessible, label)
        via = "accessibility"
    if not places:
        # For the window itself, accessibility names icon buttons that OCR cannot read.
        places = accessible_places(accessible, label)
        via = "accessibility"
    if not places:
        via = "screen words"
        places = _found(target.wid, ctx.screen.control_words(target.wid, cancel=ctx.cancel), label)
    ctx.cancel.check()
    if not places:
        return f"I cannot see {label} in {target.label}."
    if index == "only" and len(places) > 1:
        return _which(places, label)
    chosen = places[0] if index == "only" else _pick(places, index)
    if chosen is None:
        return f"I see only {len(places)} places that say {label}." if len(places) > 1 else f"I see only one {label}."
    beyond = consequential(chosen.whole.split()) - consequential(label.split())
    if beyond:
        # A click never presses more than was said: "click save" on "Save and Send" would send at tier 1.
        return f"That control says {chosen.whole}. Say click {chosen.whole} to press it; I will ask for approve submit."
    if chosen.role and chosen.role not in _TEXT_ROLES:
        # Its name came from the page or program: what the screen shows on it, and what the page says about it now,
        # must not name more than was said and approved (bind_click_context).
        approved = f"{label} {arguments.get('control', '')}"
        shown = _shown(ctx.screen, target.wid, chosen.word, ctx.cancel)
        ctx.cancel.check()
        if _uncovered(page_items(shown), approved):
            return f"That control shows {shown}. Say click {shown} to press it; I will ask for approve submit."
        marked = _uncovered(page_items(chosen.context), approved)
        if marked:
            return (f"The page also labels {label} {', '.join(marked)} now, so I did not click. "
                    f"Say click {label} again; I will ask for approve submit.")
    word, where = chosen.word, chosen.where
    popup = where is not None and where != target.wid
    popup_controls = [control for control in accessible if accessible_places([control], label)] if popup else []
    if popup:
        problem = _risky_accessible_label(accessible, label)
        if problem:
            return problem
    snapshot = ClickTarget(target.wid, target.title, target.label, bounds[target.wid], where,
                           bounds[target.wid if where is None else where])
    problem = snapshot.problem(desktop)
    ctx.cancel.check()
    if problem:
        return problem
    x, y = word.left + word.width // 2, word.top + word.height // 2
    desktop.point(x, y, window=where)
    ctx.cancel.check()
    before = take(desktop, target.wid)
    ctx.cancel.check()
    if chosen.role:
        # Absolute accessible coordinates are stale if the control moves or its
        # action/name changes. Do not fall back to a different OCR target here.
        again = _accessible(ctx.screen, target.wid)
        current = field_places(again, label) + accessible_places(again, label)
        ctx.cancel.check()
        if chosen not in current:
            return "The control changed, so I did not click."
    elif popup:
        current_controls = _accessible(ctx.screen, target.wid)
        ctx.cancel.check()
        problem = _risky_accessible_label(current_controls, label)
        if problem:
            return problem
        if any(control not in current_controls for control in popup_controls):
            return "The control changed, so I did not click."
    problem = snapshot.problem(desktop)
    ctx.cancel.check()
    if problem:
        return problem
    desktop.click(x, y, window=where)
    ctx.cancel.check()
    verdict = wait_for_change(desktop, target.wid, before, time.monotonic() + CHANGE_SECONDS, ctx.cancel)
    reason = verdict.reason if verdict.kind == CHANGED else ""
    ctx.notes["click"] = reason or (WINDOW_GONE if verdict.kind == GONE else "nothing changed after click")
    ctx.notes["click_via"] = (f"{chosen.role} by {named_by}" if chosen.role else via) + (
        f" (browser bridge not used: {bridge_problem})" if bridge_problem else "")
    if verdict.kind == GONE:
        # A window that went away is no proof of what the click did; the click is unconfirmed, never repeated.
        return (f"I clicked {label} in {target.label}, and then its window was no longer shown, so I cannot confirm "
                "what the click did. Check it before trying again.")
    if not reason:
        return f"I clicked {label} in {target.label}, but nothing visible changed. Check it before trying again."
    return f"Clicked {label} in {target.label}."


def verify_click(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    evidence = str(ctx.notes.get("click", said))
    found = ctx.notes.get("click_via")
    done = said.startswith("Clicked ") and evidence != "nothing changed after click"
    # An unconfirmed click keeps its exact evidence: contracts read it as UNKNOWN, never repeated.
    return done, f"{evidence}; found by {found}" if done and found else evidence
