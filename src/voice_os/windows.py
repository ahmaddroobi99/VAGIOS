"""Maximize, minimize, restore and close one window, each checked against the window manager.

"this" means the window the person was using: the one under Voice OS. An app
name means that app's front window; only allowlisted apps count. The Voice
OS window itself is never acted on here. Closing asks first (tier 2): the
program may still ask to save, and then the window stays open and that is
what Voice OS says.

A step that acts on one window names it before its tier is computed and
anything is asked (BOUND: Runtime._bind for closing, the keys pack's bind for
keys and pointer clicks): the window's X id, its WM_CLASS and its title
without the marks that come and go. The approval's digest covers them, so
"approve" is spent on that window or on nothing: the step runs only while
the window it would act on is still that one (moved).

Terminals: closing one ends every program in it, so "close the terminal"
means only the terminal Voice OS opened ("open the terminal": the
xfce4-terminal window titled with apps.APPS["terminal"].title_token, as
apps._candidates finds it), never the person's own terminals. When several
of those are open, nothing is asked: the person is asked to go to the one
they mean. No other terminal is closed, by name or as "this window", and the
window bound when the step was asked is checked again just before closing.
"""

from __future__ import annotations

import re
import time
from collections.abc import Mapping
from typing import Any

from voice_os.apps import resolve_app
from voice_os.dictation import OWN_TITLES, describe, plain_title, window_in_use

ACTIONS = frozenset({"maximize", "minimize", "restore"})
THIS = "this"
WAIT_SECONDS = 3.0
CLOSE_SECONDS = 5.0
_MAXIMIZED = frozenset({"maximized_vert", "maximized_horz"})
# What names the window a step acts on, once bound (binding); a parsed step holds UNBOUND in their place.
BOUND = ("wid", "class", "title")
UNBOUND = "-"
# Bound when no window was in use, and a class or title the window does not have.
NO_WINDOW = "0"
NONE = "(none)"
_LONGEST = 200
_SAID = 70
_TERMINAL = resolve_app("terminal")
_OWN_TERMINAL = "" if _TERMINAL is None else _TERMINAL.title_token


def unbound() -> dict[str, str]:
    """BOUND as a parsed step holds it, before Runtime._bind names the window."""
    return dict.fromkeys(BOUND, UNBOUND)


def _argument(text: str) -> str:
    """``text`` as a step argument may hold it: one line without the characters the argument check refuses
    (voice_os.registry.validate), at most _LONGEST characters; NONE for nothing."""
    kept = "".join(" " if char in "\n;|&$`" or not char.isprintable() else char for char in text)
    flat = " ".join(kept.split())[:_LONGEST].strip()
    return flat if flat and flat != UNBOUND else NONE


def binding(desktop: Any, wid: int | None) -> dict[str, str]:
    """What names window ``wid`` now (BOUND); NO_WINDOW for none. Raises when the window cannot be read.

    The title is read without the unsaved-change and notification marks (voice_os.dictation.plain_title): typing
    in the editor or a new message must not make it another window.
    """
    if wid is None:
        return {"wid": NO_WINDOW, "class": NONE, "title": NONE}
    return {"wid": str(wid), "class": _argument(str(desktop.wm_class(wid) or "")),
            "title": _argument(plain_title(str(desktop.title(wid) or "")))}


def bound(arguments: Mapping[str, object]) -> bool:
    """True when the step names its window, as Runtime._bind leaves it."""
    return all(arguments.get(key, UNBOUND) != UNBOUND for key in BOUND)


def bound_ok(arguments: Mapping[str, object]) -> bool:
    """The argument check for BOUND: all UNBOUND (as parsed), or a window id with its class and title."""
    values = [arguments.get(key) for key in BOUND]
    if values == [UNBOUND] * len(BOUND):
        return True
    wid, *named = values
    return (isinstance(wid, str) and re.fullmatch(r"[0-9]{1,12}", wid) is not None
            and all(isinstance(value, str) and value != UNBOUND and 0 < len(value) <= _LONGEST
                    and value.isprintable() for value in named))


def window_said(arguments: Mapping[str, object], default: str = "the window you are using") -> str:
    """The window a bound step names, as said inside a sentence ("the window titled …"); ``default`` while
    unbound, or when no window was in use."""
    if not bound(arguments) or arguments.get("wid") == NO_WINDOW:
        return default
    title = str(arguments.get("title", NONE))
    if title == NONE:
        return "the window with no title"
    if len(title) > _SAID:
        title = title[:_SAID].rsplit(" ", 1)[0] + "…"
    return f"the window titled {title}"


def moved(arguments: Mapping[str, object], desktop: Any, wid: int | None, nothing: str,
          where: str = "the window in use") -> str:
    """"" while window ``wid``, the one the step would act on now, is the window the step was asked and approved
    for; else what to say instead of acting. ``nothing`` says what was not done ("pressed nothing"), ``where`` what
    the window had to be."""
    if not bound(arguments):
        return f"I did not note which window that was for, so I {nothing}. Say it again."
    try:
        now = binding(desktop, wid)
    except Exception:
        return f"I could not check which window that is, so I {nothing}."
    if now == {key: arguments.get(key) for key in BOUND}:
        return ""
    if arguments.get("wid") == NO_WINDOW:
        return f"A window came into use after you asked, so I {nothing}. Say it again where you want it."
    asked = window_said(arguments)
    asked = f"{asked[:1].upper()}{asked[1:]}"
    if now["wid"] == arguments.get("wid"):
        return f"{asked} has changed since you asked, so I {nothing}. Say it again if you still want it."
    return f"{asked} is no longer {where}, so I {nothing}. Say it again where you want it."


def target_window(desktop: Any, window: str, minimized: int | None = None) -> tuple[int | None, str, str]:
    """(window id, label, problem). The front window of an allowlisted app, or the window in use.

    ``minimized`` is a window Voice OS minimized: "restore it" means that one,
    since a minimized window is no longer the window in use.
    """
    if window == THIS and minimized is not None and minimized in _listed(desktop) and "hidden" in _state(desktop, minimized):
        return minimized, describe(desktop, minimized).label, ""
    if window == THIS:
        found = window_in_use(desktop)
        if found is None:
            return None, "", "I cannot see a window to act on."
        return found.wid, found.label, ""
    app = resolve_app(window)
    if app is None:
        return None, "", "I can only act on the apps I can open."
    try:
        ids: set[int] = set()
        for cls in app.classes:
            ids.update(desktop.windows_by_class(cls))
        order = [wid for wid in desktop.stacking() if wid in ids and str(desktop.title(wid) or "") not in OWN_TITLES]
        # Only a window whose title holds the app's token is the app's (apps.App.title_token, as apps._candidates):
        # "the terminal" is the one Voice OS opened, never the person's own.
        order = [wid for wid in order if app.title_token in str(desktop.title(wid) or "")]
    except Exception:
        return None, app.label, f"I could not find the {app.label} window."
    if app is _TERMINAL:
        if not order:
            return None, app.label, ("The terminal Voice OS opened is not open, so I did nothing. I never act on your "
                                     "own terminals.")
        if len(order) > 1:
            return None, app.label, (f"{len(order)} terminals Voice OS opened are open, so I do not know which one "
                                     "you mean and did nothing. Go to that one and say this window instead.")
    if not order:
        return None, app.label, f"{app.label} has no open window."
    return order[-1], describe(desktop, order[-1]).label, ""


def foreign_terminal(desktop: Any, wid: int) -> str:
    """Why window ``wid`` is never closed: a terminal Voice OS did not open, whose programs closing it would end;
    "" for any other window. Its class says it is a terminal; only Voice OS's own title marks it as Voice OS's."""
    found = describe(desktop, wid)
    if found.kind != "terminal" or (_OWN_TERMINAL and _OWN_TERMINAL in found.title
                                    and "xfce4-terminal" in str(desktop.wm_class(wid))):
        return ""
    return ("That is a terminal Voice OS did not open. Closing it ends the programs in it, so I leave it open; close "
            "it yourself if you mean to.")


def _listed(desktop: Any) -> list[int]:
    try:
        return list(desktop.stacking())
    except Exception:
        return []


def _state(desktop: Any, wid: int) -> set[str]:
    try:
        return set(desktop.window_state(wid))
    except Exception:
        return set()


def _reached(state: set[str], action: str) -> bool:
    if action == "maximize":
        return _MAXIMIZED <= state and "hidden" not in state
    if action == "minimize":
        return "hidden" in state
    return not (_MAXIMIZED & state) and "hidden" not in state


def _wait(ctx: Any, check: Any, seconds: float) -> bool:
    end = time.monotonic() + seconds
    while True:
        ctx.cancel.check()
        if check():
            return True
        if time.monotonic() >= end:
            return False
        time.sleep(0.1)


_DONE = {"maximize": "maximized", "minimize": "minimized", "restore": "restored"}


def run_window_control(arguments: dict[str, str], ctx: Any) -> str:
    action = arguments["action"]
    last = ctx.notes.get("window") if action == "restore" else None
    wid, label, problem = target_window(ctx.desktop, arguments["window"], last if isinstance(last, int) else None)
    if problem or wid is None:
        return problem
    desktop = ctx.desktop
    ctx.notes["window"] = wid
    if _reached(_state(desktop, wid), action):
        return f"{label} is already {_DONE[action]}."
    if action == "maximize":
        desktop.maximize(wid)
    elif action == "minimize":
        desktop.minimize(wid)
    else:
        if "hidden" in _state(desktop, wid):
            desktop.activate(wid)
        desktop.unmaximize(wid)
    if not _wait(ctx, lambda: _reached(_state(desktop, wid), action), WAIT_SECONDS):
        return f"{label} did not change."
    return f"{label} is {_DONE[action]}."


def verify_window_control(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    wid = ctx.notes.get("window")
    if not isinstance(wid, int):
        return False, said
    state = _state(ctx.desktop, wid)
    shown = ",".join(sorted(state)) or "normal"
    return _reached(state, arguments["action"]) and said.endswith(f"{_DONE[arguments['action']]}."), f"window state {shown}"


def bind_close_window(arguments: dict[str, str], ctx: Any) -> str:
    """Before the tier and any approval (Runtime._bind): the window "close …" means now becomes part of the step
    (BOUND), so "approve" closes that window or nothing; "" when bound, else what to say. Arguments that are not
    unbound are left for the argument check."""
    if [arguments.get(key) for key in BOUND] != [UNBOUND] * len(BOUND):
        return ""
    window = arguments.get("window", "")
    wid, _label, problem = target_window(ctx.desktop, window)
    if window == THIS and wid is None:
        # No window in use: bound to none, so a window that comes into use before "approve" is never the one closed.
        arguments.update(binding(ctx.desktop, None))
        return ""
    if problem or wid is None:
        return problem or "I cannot see a window to act on."
    foreign = foreign_terminal(ctx.desktop, wid)
    if foreign:
        return foreign
    arguments.update(binding(ctx.desktop, wid))
    return ""


def run_close_window(arguments: dict[str, str], ctx: Any) -> str:
    wid, label, problem = target_window(ctx.desktop, arguments["window"])
    if problem or wid is None:
        return problem
    app = resolve_app(arguments["window"]) if arguments["window"] != THIS else None
    where = ("the window in use" if app is None else "the terminal Voice OS opened" if app is _TERMINAL
             else f"the front {app.label} window")
    # Just before closing: the window bound when it was asked, and never a terminal Voice OS did not open.
    elsewhere = moved(arguments, ctx.desktop, wid, "did not close it", where)
    if elsewhere:
        return elsewhere
    foreign = foreign_terminal(ctx.desktop, wid)
    if foreign:
        return foreign
    desktop = ctx.desktop
    ctx.notes["window"] = wid
    desktop.close_window(wid)
    # A terminal's label is "the terminal": "Closed the terminal window.", never "the the".
    name = label.removeprefix("the ")
    if _wait(ctx, lambda: wid not in desktop.stacking(), CLOSE_SECONDS):
        return f"Closed the {name} window."
    return f"{label[:1].upper()}{label[1:]} is still open. It may be asking about unsaved work; answer it there."


def verify_close_window(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    wid = ctx.notes.get("window")
    gone = isinstance(wid, int) and wid not in ctx.desktop.stacking()
    return gone and said.startswith("Closed the "), "window gone from the stacking order" if gone else "window still listed"
