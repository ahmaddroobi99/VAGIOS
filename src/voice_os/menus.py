"""Menus by keyboard: open a named menu, move to the next or previous one, close it. Never Enter.

"open the file menu" presses the menu's Alt mnemonic in the window in use,
from a table per program (VS Code, Firefox, Mousepad, Thunar), so no key is
guessed: a program or menu not in the table is refused. The window must be
in front before a key is pressed, and the menu must be seen to open: a new
menu window of the program (GTK and Firefox menus are separate X windows),
or, for programs that draw menus inside their window (VS Code), a changed
window picture (voice_os.visualcheck: a window no longer shown after the key
shows nothing). "next menu", "previous menu" and "close the menu" act only
while a menu is open. Choosing an item stays with "click <words>", which
checks the item's words and raises its tier for send, delete and the like;
this module never presses Enter, so it cannot choose an item by itself.
Every key goes through xdotool with --clearmodifiers, and Stop releases
every modifier (Desktop.release_modifiers), so no Alt or Ctrl is left held.
Only a program's own window gets a key: in a dialog Alt and a letter press
one of its buttons (Mousepad's "Save changes?" has _Don't Save, Alt+D; VS
Code's native message boxes &&Replace, &&Terminate, &&Save), so nothing is
pressed while the window in use is a dialog, a modal window, or one whose
type cannot be read.
"""

from __future__ import annotations

import time
from typing import Any

from voice_os.dictation import window_in_use
from voice_os.visualcheck import CHANGED, GONE, judge, take

ACTIONS = frozenset({"open", "close", "next", "previous"})
# The evidence of a key after which its window was no longer shown (voice_os.contracts._UNCONFIRMED).
WINDOW_GONE_AFTER_KEY = "window gone after key"
# Alt mnemonics by program, as each program's own menu bar underlines them.
MNEMONICS: dict[str, dict[str, str]] = {
    "VS Code": {"file": "f", "edit": "e", "selection": "s", "view": "v", "go": "g", "run": "r", "terminal": "t",
                "help": "h"},
    "Firefox": {"file": "f", "edit": "e", "view": "v", "history": "s", "bookmarks": "b", "tools": "t", "help": "h"},
    "Mousepad": {"file": "f", "edit": "e", "search": "s", "view": "v", "document": "d", "help": "h"},
    "thunar": {"file": "f", "edit": "e", "view": "v", "go": "g", "bookmarks": "b", "help": "h"},
}
MENU_NAMES = frozenset(name for table in MNEMONICS.values() for name in table)
_KEYS = {"close": "Escape", "next": "Right", "previous": "Left"}
# How long a menu may take to appear or to change, checked this often.
_WAIT_SECONDS = 1.2
_POLL = 0.15
# A menu opened by voice counts as open this long, for programs whose menus are not windows.
_OPEN_SECONDS = 60.0


def _popups(desktop: Any, wid: int) -> list[int]:
    try:
        return list(desktop.popups(wid))
    except Exception:
        return []


def _window_type(desktop: Any, wid: int) -> str:
    """"normal" for a program's own window, "dialog" for a dialog or a modal window, "" when it cannot be read."""
    try:
        kind = str(desktop.window_kind(wid) or "")
    except Exception:
        return ""
    try:
        modal = "modal" in set(desktop.window_state(wid))
    except Exception:
        modal = False
    if kind == "dialog" or modal:
        return "dialog"
    return kind if kind == "normal" else ""


def _shapes(desktop: Any, windows: list[int]) -> list[tuple[int, Any]]:
    shapes = []
    for window in windows:
        try:
            shapes.append((window, desktop.geometry(window)))
        except Exception:
            shapes.append((window, None))
    return shapes


def run_menu_key(arguments: dict[str, str], ctx: Any) -> str:
    action, menu = arguments["action"], arguments["menu"]
    desktop = ctx.desktop
    ctx.notes.pop("menu", None)
    target = window_in_use(desktop)
    if target is None:
        return "I cannot see a window with menus."
    if target.kind == "terminal":
        return "I will not press keys in the terminal."
    kind = _window_type(desktop, target.wid)
    if kind == "dialog":
        return (f"A dialog of {target.label} is open, so I pressed no key: in a dialog Alt and a letter press one of "
                "its buttons. Answer the dialog yourself first.")
    if kind != "normal":
        return f"I cannot tell whether that {target.label} window is a dialog, so I pressed no key."
    table = MNEMONICS.get(target.label)
    if table is None:
        return f"I do not know the menu keys of {target.label}. Say click and the menu's name instead."
    active = desktop.active_window()
    if active is None or active.id != target.wid:
        desktop.activate(target.wid)
        active = desktop.active_window()
    if active is None or active.id != target.wid:
        return f"{target.label} did not take focus, so I pressed no key."
    ctx.cancel.check()
    before_popups = _popups(desktop, target.wid)
    if action == "open":
        letter = table.get(menu)
        if letter is None:
            names = ", ".join(table)
            return f"{target.label} has no {menu} menu that I know. Its menus are: {names}."
        key = f"alt+{letter}"
    else:
        key = _KEYS[action]
        # A menu drawn inside its window (VS Code) has no window of its own: trust only a menu opened here.
        opened = ctx.notes.get("menu_open")
        drawn = isinstance(opened, tuple) and opened[0] == target.wid and time.monotonic() - opened[1] < _OPEN_SECONDS
        if not before_popups and not drawn:
            return "No menu is open."
    before = take(desktop, target.wid)
    before_shapes = _shapes(desktop, before_popups)
    ctx.cancel.check()
    desktop.key(key)
    ctx.notes["menu"] = {"key": key, "wid": target.wid, "label": target.label}
    deadline = time.monotonic() + _WAIT_SECONDS
    while True:
        ctx.cancel.check()
        after_popups = _popups(desktop, target.wid)
        # The click path's verdict (voice_os.visualcheck): a window that went away shows nothing about the key.
        verdict = judge(before, take(desktop, target.wid))
        if verdict.kind == GONE:
            ctx.notes["menu"].update(evidence="", gone=True)
            ctx.notes.pop("menu_open", None)
            return (f"I pressed {key}, and then {target.label} was no longer shown, so I cannot confirm what the key "
                    "did. Check it before trying again.")
        evidence = _seen(action, before_popups, after_popups, before_shapes, _shapes(desktop, after_popups),
                         verdict.reason if verdict.kind == CHANGED else "")
        if evidence or time.monotonic() >= deadline:
            break
        time.sleep(_POLL)
    ctx.notes["menu"]["evidence"] = evidence
    if evidence and action != "close":
        ctx.notes["menu_open"] = (target.wid, time.monotonic())
    elif evidence:
        ctx.notes.pop("menu_open", None)
    if not evidence:
        return {"open": f"The {menu} menu did not open.", "close": "The menu did not close.",
                "next": "The menu did not move.", "previous": "The menu did not move."}[action]
    if action == "open":
        return f"The {menu} menu is open. Say click and an item, next menu, or close the menu."
    if action == "close":
        return "The menu is closed."
    return "Moved to the next menu." if action == "next" else "Moved to the previous menu."


def _seen(action: str, before: list[int], after: list[int], before_shapes: list[tuple[int, Any]],
          after_shapes: list[tuple[int, Any]], picture: str) -> str:
    """What shows the key did its work, or "" when nothing does yet."""
    if action == "open":
        if after and (not before or after_shapes != before_shapes):
            return "a menu window opened"
        return f"window picture: {picture}" if picture and not after else ""
    if action == "close":
        if before and not after:
            return "the menu window closed"
        return f"window picture: {picture}" if picture and not before else ""
    if after and after_shapes != before_shapes:
        return "another menu window opened"
    return f"window picture: {picture}" if picture and not before else ""


def verify_menu_key(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    note = ctx.notes.get("menu")
    if isinstance(note, dict) and note.get("gone"):
        # The key was pressed and its window went away: unconfirmed (voice_os.contracts reads it as UNKNOWN).
        return False, WINDOW_GONE_AFTER_KEY
    evidence = str(note.get("evidence") or "") if isinstance(note, dict) else ""
    return bool(evidence), f"{note['key']}: {evidence}" if evidence and isinstance(note, dict) else said
