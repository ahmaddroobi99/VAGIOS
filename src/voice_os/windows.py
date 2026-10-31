"""Maximize, minimize, restore and close one window, each checked against the window manager.

"this" means the window the person was using: the one under Voice OS. An app
name means that app's front window; only allowlisted apps count. The Voice
OS window itself is never acted on here. Closing asks first (tier 2): the
program may still ask to save, and then the window stays open and that is
what Voice OS says.
"""

from __future__ import annotations

import time
from typing import Any

from voice_os.apps import resolve_app
from voice_os.dictation import PANEL_TITLE, describe, window_in_use

ACTIONS = frozenset({"maximize", "minimize", "restore"})
THIS = "this"
WAIT_SECONDS = 3.0
CLOSE_SECONDS = 5.0
_MAXIMIZED = frozenset({"maximized_vert", "maximized_horz"})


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
        order = [wid for wid in desktop.stacking() if wid in ids and str(desktop.title(wid) or "") != PANEL_TITLE]
    except Exception:
        return None, app.label, f"I could not find the {app.label} window."
    if not order:
        return None, app.label, f"{app.label} has no open window."
    return order[-1], describe(desktop, order[-1]).label, ""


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


def run_close_window(arguments: dict[str, str], ctx: Any) -> str:
    wid, label, problem = target_window(ctx.desktop, arguments["window"])
    if problem or wid is None:
        return problem
    desktop = ctx.desktop
    ctx.notes["window"] = wid
    desktop.close_window(wid)
    if _wait(ctx, lambda: wid not in desktop.stacking(), CLOSE_SECONDS):
        return f"Closed the {label} window."
    return f"{label} is still open. It may be asking about unsaved work; answer it there."


def verify_close_window(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    wid = ctx.notes.get("window")
    gone = isinstance(wid, int) and wid not in ctx.desktop.stacking()
    return gone and said.startswith("Closed the "), "window gone from the stacking order" if gone else "window still listed"
